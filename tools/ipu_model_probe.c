/*
 * Minimal Sigmastar IPU model loader probe.
 *
 * This intentionally avoids camera/SCL/VENC plumbing. It only checks whether
 * the board runtime can open an offline .img model and report tensor metadata.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "mi_sys.h"
#include "mi_ipu.h"

static const char *format_name(MI_IPU_ELEMENT_FORMAT fmt)
{
    switch (fmt)
    {
    case MI_IPU_FORMAT_U8:
        return "U8";
    case MI_IPU_FORMAT_NV12:
        return "NV12";
    case MI_IPU_FORMAT_INT16:
        return "INT16";
    case MI_IPU_FORMAT_INT32:
        return "INT32";
    case MI_IPU_FORMAT_INT8:
        return "INT8";
    case MI_IPU_FORMAT_FP32:
        return "FP32";
    case MI_IPU_FORMAT_ARGB8888:
        return "ARGB8888";
    case MI_IPU_FORMAT_ABGR8888:
        return "ABGR8888";
    case MI_IPU_FORMAT_GRAY:
        return "GRAY";
    case MI_IPU_FORMAT_COMPLEX64:
        return "COMPLEX64";
    case MI_IPU_FORMAT_UINT16:
        return "UINT16";
    default:
        return "UNKNOWN";
    }
}

static const char *layout_name(MI_IPU_LayoutType_e layout)
{
    switch (layout)
    {
    case E_IPU_LAYOUT_TYPE_NHWC:
        return "NHWC";
    case E_IPU_LAYOUT_TYPE_NCHW:
        return "NCHW";
    default:
        return "UNKNOWN";
    }
}

static void print_tensor_desc(const char *prefix, MI_U32 index, const MI_IPU_TensorDesc_t *desc)
{
    MI_U32 i;

    printf("%s[%u]\n", prefix, index);
    printf("  name=%s\n", desc->name);
    printf("  dim=%u shape=", desc->u32TensorDim);
    for (i = 0; i < desc->u32TensorDim && i < MI_IPU_MAX_TENSOR_DIM; ++i)
    {
        printf("%s%u", i == 0 ? "" : "x", desc->u32TensorShape[i]);
    }
    printf("\n");
    printf("  format=%s(%d) layout=%s(%d)\n", format_name(desc->eElmFormat), desc->eElmFormat,
           layout_name(desc->eLayoutType), desc->eLayoutType);
    printf("  buf_size=%u aligned_buf_size=%d scalar=%f zero_point=%lld\n", desc->u32BufSize,
           desc->s32AlignedBufSize, desc->fScalar, (long long)desc->s64ZeroPoint);
    printf("  stride=%u width_align=%u height_align=%u shared_buf_idx=%d\n", desc->u32InnerMostStride,
           desc->u32InputWidthAlignment, desc->u32InputHeightAlignment, desc->s32SharedBufIdx);
}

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

    /* ponytail: probe-only; reopen per read instead of carrying file state. */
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

int main(int argc, char **argv)
{
    const char *model_path;
    MI_S32 ret;
    MI_U32 i;
    MI_IPU_OfflineModelStaticInfo_t info;
    MI_IPU_DevAttr_t dev_attr;
    MI_IPUChnAttr_t chn_attr;
    MI_IPU_CHN chn = 0;
    MI_IPU_SubNet_InputOutputDesc_t desc;
    int sys_inited = 0;
    int dev_created = 0;
    int chn_created = 0;

    if (argc != 2)
    {
        fprintf(stderr, "usage: %s MODEL.img\n", argv[0]);
        return 2;
    }
    model_path = argv[1];

    printf("model=%s\n", model_path);
    printf("mi_ipu_api=%s header=%s\n", MI_IPU_API_VERSION, MI_IPU_HEAD_VER);

    memset(&info, 0, sizeof(info));
    ret = MI_IPU_GetOfflineModeStaticInfo(read_model, (char *)model_path, &info);
    if (check_ret("MI_IPU_GetOfflineModeStaticInfo", ret) != 0)
    {
        return 1;
    }

    printf("static.variable_buffer_size=%u\n", info.u32VariableBufferSize);
    printf("static.offline_model_size=%u\n", info.u32OfflineModelSize);
    printf("static.batch_mode=%d total_batch_types=%u subnet_num=%u ipu_work_mode=%d model_type=%d\n",
           info.eBatchMode, info.u32TotalBatchNumTypes, info.u32SubNetNum, info.eIpuWorkMode, info.eIpuModelType);
    printf("static.batch_types=");
    for (i = 0; i < info.u32TotalBatchNumTypes && i < MI_IPU_MAX_BATCH_TYPE_NUM; ++i)
    {
        printf("%s%u", i == 0 ? "" : ",", info.au32BatchNumTypes[i]);
    }
    printf("\n");

    ret = MI_SYS_Init(0);
    if (check_ret("MI_SYS_Init", ret) != 0)
    {
        return 1;
    }
    sys_inited = 1;

    memset(&dev_attr, 0, sizeof(dev_attr));
    dev_attr.u32MaxVariableBufSize = info.u32VariableBufferSize;
    ret = MI_IPU_CreateDevice(&dev_attr, NULL, NULL, 0);
    if (check_ret("MI_IPU_CreateDevice", ret) != 0)
    {
        goto fail;
    }
    dev_created = 1;

    memset(&chn_attr, 0, sizeof(chn_attr));
    chn_attr.u32InputBufDepth = 1;
    chn_attr.u32OutputBufDepth = 1;
    chn_attr.u32BatchMax = 1;
    ret = MI_IPU_CreateCHN(&chn, &chn_attr, read_model, (char *)model_path);
    if (check_ret("MI_IPU_CreateCHN", ret) != 0)
    {
        goto fail;
    }
    chn_created = 1;
    printf("channel=%u\n", chn);

    memset(&desc, 0, sizeof(desc));
    ret = MI_IPU_GetInOutTensorDesc(chn, &desc);
    if (check_ret("MI_IPU_GetInOutTensorDesc", ret) != 0)
    {
        goto fail;
    }

    printf("inputs=%u outputs=%u\n", desc.u32InputTensorCount, desc.u32OutputTensorCount);
    for (i = 0; i < desc.u32InputTensorCount && i < MI_IPU_MAX_INPUT_TENSOR_CNT; ++i)
    {
        print_tensor_desc("input", i, &desc.astMI_InputTensorDescs[i]);
    }
    for (i = 0; i < desc.u32OutputTensorCount && i < MI_IPU_MAX_OUTPUT_TENSOR_CNT; ++i)
    {
        print_tensor_desc("output", i, &desc.astMI_OutputTensorDescs[i]);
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
    return 0;

fail:
    if (chn_created)
    {
        MI_IPU_DestroyCHN(chn);
    }
    if (dev_created)
    {
        MI_IPU_DestroyDevice();
    }
    if (sys_inited)
    {
        MI_SYS_Exit(0);
    }
    return 1;
}
