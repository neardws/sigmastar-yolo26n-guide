/*
 * Minimal offline YOLO26n IPU runner.
 *
 * Usage:
 *   yolo26n_offline_runner MODEL.img INPUT_NV12.bin OUTPUT.bin
 *
 * This intentionally stops at one MI_IPU_Invoke call. Detection decode stays
 * off-board until the runtime path is proven.
 */
#include <errno.h>
#include <malloc.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/time.h>

#include "mi_sys.h"
#include "mi_ipu.h"

#define CACHE_LINE_SIZE 64
#define ALIGN_UP(value, align) (((value) + (align) - 1) & ~((align) - 1))

static int check_ret(const char *name, MI_S32 ret)
{
    if (ret != MI_SUCCESS)
    {
        printf("%s failed: ret=%d hex=0x%x\n", name, ret, ret);
        return -1;
    }
    printf("%s ok\n", name);
    return 0;
}

static int read_model(void *dst_buf, int offset, int size, char *ctx)
{
    FILE *fp;
    size_t nread;

    fp = fopen(ctx, "rb");
    if (fp == NULL)
    {
        return -1;
    }
    if (fseek(fp, offset, SEEK_SET) != 0)
    {
        fclose(fp);
        return -1;
    }
    nread = fread(dst_buf, 1, (size_t)size, fp);
    fclose(fp);
    return nread == (size_t)size ? 0 : -1;
}

static int read_exact_file(const char *path, void *buf, size_t expected_size)
{
    FILE *fp;
    size_t nread;
    int extra;

    fp = fopen(path, "rb");
    if (fp == NULL)
    {
        printf("open input failed: %s: %s\n", path, strerror(errno));
        return -1;
    }

    nread = fread(buf, 1, expected_size, fp);
    extra = fgetc(fp);
    fclose(fp);

    if (nread != expected_size || extra != EOF)
    {
        printf("input size mismatch: expected=%lu read=%lu extra=%s\n",
               (unsigned long)expected_size, (unsigned long)nread, extra == EOF ? "no" : "yes");
        return -1;
    }
    return 0;
}

static int write_exact_file(const char *path, const void *buf, size_t size)
{
    FILE *fp;
    size_t nwritten;

    fp = fopen(path, "wb");
    if (fp == NULL)
    {
        printf("open output failed: %s: %s\n", path, strerror(errno));
        return -1;
    }

    nwritten = fwrite(buf, 1, size, fp);
    if (fclose(fp) != 0 || nwritten != size)
    {
        printf("write output failed: %s\n", path);
        return -1;
    }
    return 0;
}

static MI_IPU_TensorVector_t *alloc_tensor_vector(void)
{
    size_t size = ALIGN_UP(sizeof(MI_IPU_TensorVector_t), CACHE_LINE_SIZE);
    MI_IPU_TensorVector_t *vec = memalign(CACHE_LINE_SIZE, size);
    if (vec != NULL)
    {
        memset(vec, 0, size);
    }
    return vec;
}

static long long now_us(void)
{
    struct timeval tv;
    gettimeofday(&tv, NULL);
    return (long long)tv.tv_sec * 1000000LL + tv.tv_usec;
}

static long read_status_kb(const char *key)
{
    FILE *fp = fopen("/proc/self/status", "r");
    char line[256];
    long value = -1;
    size_t key_len = strlen(key);

    if (fp == NULL)
    {
        return -1;
    }
    while (fgets(line, sizeof(line), fp) != NULL)
    {
        if (strncmp(line, key, key_len) == 0)
        {
            sscanf(line + key_len, "%ld", &value);
            break;
        }
    }
    fclose(fp);
    return value;
}

static long read_meminfo_kb(const char *key)
{
    FILE *fp = fopen("/proc/meminfo", "r");
    char line[256];
    long value = -1;
    size_t key_len = strlen(key);

    if (fp == NULL)
    {
        return -1;
    }
    while (fgets(line, sizeof(line), fp) != NULL)
    {
        if (strncmp(line, key, key_len) == 0)
        {
            sscanf(line + key_len, "%ld", &value);
            break;
        }
    }
    fclose(fp);
    return value;
}

static void print_resource(const char *stage, MI_U32 variable_size, MI_U32 input_size, MI_U32 output_size)
{
    printf("resource stage=%s vmrss_kb=%ld vmhwm_kb=%ld memfree_kb=%ld memavailable_kb=%ld "
           "variable_buffer_size=%u input_buffer_size=%u output_buffer_size=%u\n",
           stage, read_status_kb("VmRSS:"), read_status_kb("VmHWM:"), read_meminfo_kb("MemFree:"),
           read_meminfo_kb("MemAvailable:"), variable_size, input_size, output_size);
}

int main(int argc, char **argv)
{
    const char *model_path;
    const char *input_path;
    const char *output_path;
    MI_IPU_OfflineModelStaticInfo_t info = {0};
    MI_IPU_DevAttr_t dev_attr;
    MI_IPUChnAttr_t chn_attr;
    MI_IPU_SubNet_InputOutputDesc_t desc;
    MI_IPU_TensorVector_t *input_vec = NULL;
    MI_IPU_TensorVector_t *output_vec = NULL;
    MI_IPU_CHN chn = 0;
    MI_U32 input_size = 0;
    MI_U32 output_size = 0;
    MI_S32 ret;
    long long start_us;
    long long elapsed_us;
    long long min_us = 0;
    long long max_us = 0;
    long long sum_us = 0;
    int loops = 1;
    int warmup = 0;
    int i;
    int sys_inited = 0;
    int dev_created = 0;
    int chn_created = 0;
    int input_got = 0;
    int output_got = 0;
    int exit_code = 1;

    if (argc != 4 && argc != 6)
    {
        fprintf(stderr, "usage: %s MODEL.img INPUT_NV12.bin OUTPUT.bin [LOOPS WARMUP]\n", argv[0]);
        return 2;
    }

    model_path = argv[1];
    input_path = argv[2];
    output_path = argv[3];
    if (argc == 6)
    {
        loops = atoi(argv[4]);
        warmup = atoi(argv[5]);
        if (loops <= 0 || warmup < 0)
        {
            fprintf(stderr, "LOOPS must be > 0 and WARMUP must be >= 0\n");
            return 2;
        }
    }

    printf("model=%s\n", model_path);
    printf("input=%s\n", input_path);
    printf("output=%s\n", output_path);
    printf("loops=%d warmup=%d\n", loops, warmup);
    printf("mi_ipu_api=%s header=%s\n", MI_IPU_API_VERSION, MI_IPU_HEAD_VER);
    print_resource("start", 0, 0, 0);

    memset(&info, 0, sizeof(info));
    ret = MI_IPU_GetOfflineModeStaticInfo(read_model, (char *)model_path, &info);
    if (check_ret("MI_IPU_GetOfflineModeStaticInfo", ret) != 0)
    {
        goto cleanup;
    }
    printf("static.variable_buffer_size=%u\n", info.u32VariableBufferSize);
    printf("static.offline_model_size=%u\n", info.u32OfflineModelSize);

    ret = MI_SYS_Init(0);
    if (check_ret("MI_SYS_Init", ret) != 0)
    {
        goto cleanup;
    }
    sys_inited = 1;

    memset(&dev_attr, 0, sizeof(dev_attr));
    dev_attr.u32MaxVariableBufSize = info.u32VariableBufferSize;
    ret = MI_IPU_CreateDevice(&dev_attr, NULL, NULL, 0);
    if (check_ret("MI_IPU_CreateDevice", ret) != 0)
    {
        goto cleanup;
    }
    dev_created = 1;
    print_resource("after_device", info.u32VariableBufferSize, 0, 0);

    memset(&chn_attr, 0, sizeof(chn_attr));
    chn_attr.u32InputBufDepth = 1;
    chn_attr.u32OutputBufDepth = 1;
    chn_attr.u32BatchMax = 1;
    ret = MI_IPU_CreateCHN(&chn, &chn_attr, read_model, (char *)model_path);
    if (check_ret("MI_IPU_CreateCHN", ret) != 0)
    {
        goto cleanup;
    }
    chn_created = 1;
    printf("channel=%u\n", chn);
    print_resource("after_channel", info.u32VariableBufferSize, 0, 0);

    memset(&desc, 0, sizeof(desc));
    ret = MI_IPU_GetInOutTensorDesc(chn, &desc);
    if (check_ret("MI_IPU_GetInOutTensorDesc", ret) != 0)
    {
        goto cleanup;
    }

    if (desc.u32InputTensorCount != 1 || desc.u32OutputTensorCount != 1)
    {
        printf("unexpected tensor count: inputs=%u outputs=%u\n",
               desc.u32InputTensorCount, desc.u32OutputTensorCount);
        goto cleanup;
    }

    input_size = desc.astMI_InputTensorDescs[0].u32BufSize;
    output_size = desc.astMI_OutputTensorDescs[0].u32BufSize;
    printf("input_name=%s input_size=%u format=%d layout=%d\n",
           desc.astMI_InputTensorDescs[0].name, input_size,
           desc.astMI_InputTensorDescs[0].eElmFormat,
           desc.astMI_InputTensorDescs[0].eLayoutType);
    printf("output_name=%s output_size=%u format=%d layout=%d\n",
           desc.astMI_OutputTensorDescs[0].name, output_size,
           desc.astMI_OutputTensorDescs[0].eElmFormat,
           desc.astMI_OutputTensorDescs[0].eLayoutType);
    print_resource("after_desc", info.u32VariableBufferSize, input_size, output_size);

    input_vec = alloc_tensor_vector();
    output_vec = alloc_tensor_vector();
    if (input_vec == NULL || output_vec == NULL)
    {
        printf("tensor vector allocation failed\n");
        goto cleanup;
    }

    ret = MI_IPU_GetInputTensors(chn, input_vec);
    if (check_ret("MI_IPU_GetInputTensors", ret) != 0)
    {
        goto cleanup;
    }
    input_got = 1;

    ret = MI_IPU_GetOutputTensors(chn, output_vec);
    if (check_ret("MI_IPU_GetOutputTensors", ret) != 0)
    {
        goto cleanup;
    }
    output_got = 1;
    print_resource("after_tensors", info.u32VariableBufferSize, input_size, output_size);

    if (read_exact_file(input_path, input_vec->astArrayTensors[0].ptTensorData[0], input_size) != 0)
    {
        goto cleanup;
    }
    ret = MI_SYS_FlushInvCache(input_vec->astArrayTensors[0].ptTensorData[0], input_size);
    if (check_ret("MI_SYS_FlushInvCache(input)", ret) != 0)
    {
        goto cleanup;
    }

    for (i = 0; i < warmup; ++i)
    {
        ret = MI_IPU_Invoke(chn, input_vec, output_vec);
        if (ret != MI_SUCCESS)
        {
            printf("MI_IPU_Invoke warmup failed: index=%d ret=%d hex=0x%x\n", i, ret, ret);
            goto cleanup;
        }
    }
    if (warmup > 0)
    {
        printf("warmup_done=%d\n", warmup);
    }

    for (i = 0; i < loops; ++i)
    {
        start_us = now_us();
        ret = MI_IPU_Invoke(chn, input_vec, output_vec);
        elapsed_us = now_us() - start_us;
        if (ret != MI_SUCCESS)
        {
            printf("MI_IPU_Invoke failed: index=%d ret=%d hex=0x%x\n", i, ret, ret);
            goto cleanup;
        }
        printf("invoke_us[%d]=%lld\n", i, elapsed_us);
        if (i == 0 || elapsed_us < min_us)
        {
            min_us = elapsed_us;
        }
        if (i == 0 || elapsed_us > max_us)
        {
            max_us = elapsed_us;
        }
        sum_us += elapsed_us;
    }
    printf("MI_IPU_Invoke ok\n");
    printf("perf loops=%d warmup=%d min_us=%lld mean_us=%.2f max_us=%lld fps=%.2f\n",
           loops, warmup, min_us, (double)sum_us / loops, max_us, 1000000.0 * loops / (double)sum_us);
    print_resource("after_perf", info.u32VariableBufferSize, input_size, output_size);

    if (write_exact_file(output_path, output_vec->astArrayTensors[0].ptTensorData[0], output_size) != 0)
    {
        goto cleanup;
    }
    printf("wrote_output_bytes=%u\n", output_size);
    exit_code = 0;

cleanup:
    print_resource("before_cleanup", info.u32VariableBufferSize, input_size, output_size);
    if (input_got)
    {
        check_ret("MI_IPU_PutInputTensors", MI_IPU_PutInputTensors(chn, input_vec));
    }
    if (output_got)
    {
        check_ret("MI_IPU_PutOutputTensors", MI_IPU_PutOutputTensors(chn, output_vec));
    }
    if (chn_created)
    {
        check_ret("MI_IPU_DestroyCHN", MI_IPU_DestroyCHN(chn));
    }
    if (dev_created)
    {
        check_ret("MI_IPU_DestroyDevice", MI_IPU_DestroyDevice());
    }
    if (sys_inited)
    {
        check_ret("MI_SYS_Exit", MI_SYS_Exit(0));
    }
    free(input_vec);
    free(output_vec);
    return exit_code;
}
