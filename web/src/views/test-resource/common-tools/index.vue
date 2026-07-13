<template>
  <AppPage>
    <n-card title="常用工具" rounded-10 :bordered="false" class="resource-card">
      <n-tabs v-model:value="activeTool" type="line" animated>
        <n-tab-pane name="json" tab="JSON 格式化">
          <n-space vertical :size="12" class="tool-panel">
            <n-space>
              <n-button type="primary" @click="formatJson">格式化</n-button>
              <n-button @click="compressJson">压缩</n-button>
              <n-button @click="copyText(jsonInput)">复制输入</n-button>
              <n-button @click="copyText(jsonOutput)">复制结果</n-button>
              <n-button quaternary @click="clearJson">清空</n-button>
            </n-space>
            <n-grid :cols="2" :x-gap="12" responsive="screen" item-responsive>
              <n-gi span="2 m:1">
                <n-input
                  v-model:value="jsonInput"
                  type="textarea"
                  placeholder="粘贴 JSON 文本"
                  :autosize="{ minRows: 14, maxRows: 22 }"
                />
              </n-gi>
              <n-gi span="2 m:1">
                <n-input
                  v-model:value="jsonOutput"
                  type="textarea"
                  readonly
                  placeholder="格式化结果"
                  :autosize="{ minRows: 14, maxRows: 22 }"
                />
              </n-gi>
            </n-grid>
          </n-space>
        </n-tab-pane>

        <n-tab-pane name="timestamp" tab="时间戳转换">
          <n-space vertical :size="12" class="tool-panel">
            <n-grid :cols="2" :x-gap="12" :y-gap="12" responsive="screen" item-responsive>
              <n-gi span="2 m:1">
                <n-card size="small" title="时间戳 → 日期" :bordered="false">
                  <n-space vertical>
                    <n-input v-model:value="tsInput" placeholder="秒级或毫秒级时间戳" />
                    <n-button type="primary" @click="convertTsToDate">转换</n-button>
                    <n-input v-model:value="tsToDateResult" readonly placeholder="转换结果" />
                  </n-space>
                </n-card>
              </n-gi>
              <n-gi span="2 m:1">
                <n-card size="small" title="日期 → 时间戳" :bordered="false">
                  <n-space vertical>
                    <n-date-picker v-model:value="datePickerValue" type="datetime" style="width: 100%" />
                    <n-button type="primary" @click="convertDateToTs">转换</n-button>
                    <n-input :value="dateToTsResult" readonly placeholder="秒 / 毫秒" />
                  </n-space>
                </n-card>
              </n-gi>
            </n-grid>
            <n-button quaternary @click="fillNowTimestamp">填入当前时间戳</n-button>
          </n-space>
        </n-tab-pane>

        <n-tab-pane name="base64" tab="Base64">
          <n-space vertical :size="12" class="tool-panel">
            <n-space>
              <n-button type="primary" @click="encodeBase64">编码</n-button>
              <n-button type="primary" secondary @click="decodeBase64">解码</n-button>
              <n-button @click="copyText(base64Text)">复制</n-button>
              <n-button quaternary @click="base64Text = ''">清空</n-button>
            </n-space>
            <n-input
              v-model:value="base64Text"
              type="textarea"
              placeholder="输入原文或 Base64 文本"
              :autosize="{ minRows: 12, maxRows: 20 }"
            />
            <n-alert v-if="base64Error" type="error" :bordered="false">{{ base64Error }}</n-alert>
          </n-space>
        </n-tab-pane>

        <n-tab-pane name="url" tab="URL 编解码">
          <n-space vertical :size="12" class="tool-panel">
            <n-space>
              <n-button type="primary" @click="encodeUrl">编码</n-button>
              <n-button type="primary" secondary @click="decodeUrl">解码</n-button>
              <n-button @click="copyText(urlText)">复制</n-button>
              <n-button quaternary @click="urlText = ''">清空</n-button>
            </n-space>
            <n-input
              v-model:value="urlText"
              type="textarea"
              placeholder="输入需要编码或解码的 URL / 参数"
              :autosize="{ minRows: 12, maxRows: 20 }"
            />
            <n-alert v-if="urlError" type="error" :bordered="false">{{ urlError }}</n-alert>
          </n-space>
        </n-tab-pane>
      </n-tabs>
    </n-card>
  </AppPage>
</template>

<script setup>
import { ref } from 'vue'
import { formatDateTime } from '@/utils'

const activeTool = ref('json')

const jsonInput = ref('')
const jsonOutput = ref('')

const tsInput = ref('')
const tsToDateResult = ref('')
const datePickerValue = ref(Date.now())
const dateToTsResult = ref('')

const base64Text = ref('')
const base64Error = ref('')

const urlText = ref('')
const urlError = ref('')

function formatJson() {
  jsonOutput.value = ''
  if (!jsonInput.value.trim()) return
  try {
    jsonOutput.value = JSON.stringify(JSON.parse(jsonInput.value), null, 2)
  } catch (error) {
    jsonOutput.value = `JSON 解析失败: ${error.message}`
  }
}

function compressJson() {
  jsonOutput.value = ''
  if (!jsonInput.value.trim()) return
  try {
    jsonOutput.value = JSON.stringify(JSON.parse(jsonInput.value))
  } catch (error) {
    jsonOutput.value = `JSON 解析失败: ${error.message}`
  }
}

function clearJson() {
  jsonInput.value = ''
  jsonOutput.value = ''
}

function convertTsToDate() {
  const raw = tsInput.value.trim()
  if (!raw) return
  let ts = Number(raw)
  if (Number.isNaN(ts)) {
    tsToDateResult.value = '请输入有效数字'
    return
  }
  if (String(Math.trunc(ts)).length <= 10) ts *= 1000
  const date = new Date(ts)
  if (Number.isNaN(date.getTime())) {
    tsToDateResult.value = '无效时间戳'
    return
  }
  tsToDateResult.value = formatDateTime(date)
}

function convertDateToTs() {
  const date = new Date(datePickerValue.value)
  if (Number.isNaN(date.getTime())) {
    dateToTsResult.value = ''
    return
  }
  const ms = date.getTime()
  dateToTsResult.value = `秒: ${Math.floor(ms / 1000)}    毫秒: ${ms}`
}

function fillNowTimestamp() {
  tsInput.value = String(Date.now())
  convertTsToDate()
}

function encodeBase64() {
  base64Error.value = ''
  try {
    base64Text.value = btoa(unescape(encodeURIComponent(base64Text.value)))
  } catch (error) {
    base64Error.value = `编码失败: ${error.message}`
  }
}

function decodeBase64() {
  base64Error.value = ''
  try {
    base64Text.value = decodeURIComponent(escape(atob(base64Text.value.trim())))
  } catch (error) {
    base64Error.value = `解码失败: ${error.message}`
  }
}

function encodeUrl() {
  urlError.value = ''
  try {
    urlText.value = encodeURIComponent(urlText.value)
  } catch (error) {
    urlError.value = `编码失败: ${error.message}`
  }
}

function decodeUrl() {
  urlError.value = ''
  try {
    urlText.value = decodeURIComponent(urlText.value)
  } catch (error) {
    urlError.value = `解码失败: ${error.message}`
  }
}

async function copyText(text) {
  if (!text) {
    window.$message?.warning('没有可复制的内容')
    return
  }
  try {
    await navigator.clipboard.writeText(text)
    window.$message?.success('已复制')
  } catch {
    window.$message?.error('复制失败，请手动复制')
  }
}
</script>

<style scoped>
.resource-card {
  width: 100%;
}

.tool-panel {
  padding-top: 4px;
}
</style>
