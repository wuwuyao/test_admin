<script setup>
import { ref, reactive } from 'vue'
import {
  NSelect,
  NForm,
  NFormItem,
  NInput,
  NSwitch,
  NButton,
  useMessage,
} from 'naive-ui'
import CommonPage from '@/components/page/CommonPage.vue'
import api from '@/api'

const modalFormRef = ref(null)
const message = useMessage()
const loading = ref(false)

const model = reactive({
  env: '',
  user_id: '',
  symbol: '',
  use_mark_price: false,
  mark_price: null,
})

// 环境选项
const even_op = [
  { label: '测试环境', value: 'test' },
  { label: '预发布环境', value: 'pre' },
]



// 交易对选项
const trad_op = [
  { label: 'BTC_USDT', value: 'btc_usdt' },
  { label: 'ETH_USDT', value: 'eth_usdt' },
  { label: 'SOL_USDT', value: 'sol_usdt' },
]

const rules = {
  env: [{ required: true, message: '请选择环境', trigger: ['blur', 'change'] }],
  symbol: [{ required: true, message: '请选择交易对', trigger: ['blur', 'change'] }],
  mark_price: [
    {
      validator: (rule, value) => {
        if (model.use_mark_price) {
          return value !== null && value !== undefined && value !== ''
        }
        return true
      },
      message: '请输入指定标记价格',
      trigger: ['blur', 'change'],
    },
  ],
}

// 提交处理
async function handleSubmit() {
  try {
    if (!modalFormRef.value) return
    await modalFormRef.value.validate()

    loading.value = true

    // TODO: 实现提交逻辑

  } catch (error) {
    console.error('提交失败:', error)
    message.error(error.message || '提交失败，请重试')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <CommonPage :show-header="true">
    <div class="flex">
      <div class="flex-1">
        <NForm
          ref="modalFormRef"
          label-placement="left"
          label-align="left"
          :label-width="100"
          :model="model"
          :rules="rules"
        >
          <NFormItem path="env" class="mr-30" label="环境">
            <NSelect
              v-model:value="model.env"
              :options="even_op"
              placeholder="请选择环境"
              class="w-420"
            />
          </NFormItem>
       

          <NFormItem path="symbol" class="mr-30" label="交易对">
            <NSelect
              v-model:value="model.symbol"
              :options="trad_op"
              placeholder="请选择交易对"
              class="w-420"
            />
          </NFormItem>

          <NFormItem path="use_mark_price" label="开启标记价格">
            <NSwitch v-model:value="model.use_mark_price" />
          </NFormItem>

          <NFormItem v-if="model.use_mark_price" path="mark_price" label="标记价格">
            <NInput
              v-model:value="model.mark_price"
              clearable
              placeholder="请输入指定标记价格"
              style="width: 420px"
            />
          </NFormItem>

          <NFormItem>
            <NButton type="primary" :loading="loading" @click="handleSubmit">
              确认
            </NButton>
          </NFormItem>
        </NForm>
      </div>
    </div>
  </CommonPage>
</template>

<style scoped>
.n-form-item .n-form-item-label {
  text-align: left !important;
}
</style>