<template>
  <div class="fade-in">
    <div class="page-head">
      <div>
        <h1 class="page-title">发货管理</h1>
        <div class="page-sub">打印送货单 → 司机微信扫码接单 → 运输 → 签收</div>
      </div>
      <el-button type="primary" icon="Plus" @click="shipDialog = true">新建发货单</el-button>
    </div>

    <div class="card">
      <div class="toolbar">
        <el-segmented v-model="q.status" :options="statusOptions" @change="search" />
        <span class="spacer" />
        <el-input v-model="q.keyword" placeholder="发货单号 / 司机 / 车牌" prefix-icon="Search" clearable style="width: 240px" @change="search" />
      </div>

      <el-table v-loading="loading" :data="rows" @row-click="(r) => openDetail(r)">
        <el-table-column label="发货单号" width="190">
          <template #default="{ row }">
            <div class="mono">{{ row.shipment_no }}</div>
            <div class="muted small">{{ row.created_at }}</div>
          </template>
        </el-table-column>
        <el-table-column label="配送方式" width="100"><template #default="{ row }">{{ row.mode_text }}</template></el-table-column>
        <el-table-column label="司机" min-width="170">
          <template #default="{ row }">
            <template v-if="row.claimed">
              <div>{{ row.driver_name }} <span class="muted">{{ row.driver_phone }}</span></div>
              <div class="muted small">{{ row.plate_no || '未填车牌' }}</div>
            </template>
            <el-tag v-else type="warning" effect="plain" round>等待司机扫码</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="配送点" min-width="220">
          <template #default="{ row }">
            <div class="ellipsis">{{ row.orders.map((o) => o.contact_name).join('、') }}</div>
            <div class="progress">
              <el-progress :percentage="row.stop_count ? Math.round((row.signed_count / row.stop_count) * 100) : 0" :stroke-width="6" :show-text="false" color="#34C759" />
              <span class="small muted">{{ row.signed_count }}/{{ row.stop_count }} 已签收</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90" align="center">
          <template #default="{ row }"><el-tag :type="shipStatusType(row.status)">{{ row.status_text }}</el-tag></template>
        </el-table-column>
        <el-table-column label="操作" width="200" align="center">
          <template #default="{ row }">
            <el-button text type="primary" icon="Printer" @click.stop="print(row)">送货单</el-button>
            <el-button text type="primary" @click.stop="openDetail(row)">详情</el-button>
          </template>
        </el-table-column>
        <template #empty><el-empty description="暂无发货单" /></template>
      </el-table>

      <el-pagination
        v-model:current-page="q.page"
        :page-size="q.size"
        :total="total"
        layout="total, prev, pager, next"
        background
        @current-change="load"
      />
    </div>

    <!-- 详情 -->
    <el-drawer append-to-body v-model="drawer" size="580px" :title="cur ? `发货单 ${cur.shipment_no}` : ''">
      <div v-if="cur">
        <div class="head-card">
          <div class="qr-box">
            <img v-if="qrUrl" :src="qrUrl" alt="小程序码" />
            <div v-else class="qr-loading">生成中…</div>
          </div>
          <div class="head-info">
            <el-tag :type="shipStatusType(cur.status)" effect="dark" round size="large">{{ cur.status_text }}</el-tag>
            <div class="head-line">{{ cur.mode_text }}<span v-if="cur.eta"> · 预计 {{ cur.eta }}</span></div>
            <div class="head-line">
              <template v-if="cur.claimed">司机 {{ cur.driver_name }} {{ cur.driver_phone }} {{ cur.plate_no }}</template>
              <span v-else class="muted">司机用微信扫左侧小程序码即可接单</span>
            </div>
            <div class="head-actions">
              <el-button size="small" icon="Printer" @click="print(cur)">打印送货单</el-button>
              <el-button size="small" icon="Download" @click="downloadQr">下载小程序码</el-button>
              <el-button v-if="cur.claimed && cur.status === 'pending'" size="small" type="danger" plain @click="resetDriver">重置司机</el-button>
            </div>
          </div>
        </div>

        <div v-if="cur.last_located_at" class="kv loc">
          <div class="kv-row">
            <span class="k">最后位置</span>
            <span class="v">
              {{ cur.last_located_at }}
              <a v-if="!TMAP_KEY" :href="mapUrl" target="_blank">在地图中查看 ↗</a>
            </span>
          </div>
        </div>

        <TrackMap
          v-if="TMAP_KEY && cur.path && (cur.path.length || mapStops.some((s) => s.lat != null))"
          :key="cur.id"
          class="map"
          :path="cur.path"
          :driver="driverPos"
          :stops="mapStops"
        />

        <div class="section-label">配送点（{{ cur.signed_count }}/{{ cur.stop_count }} 已签收）</div>
        <div class="stops">
          <div v-for="(o, i) in cur.orders" :key="o.id" class="stop" @click="openOrder(o.id)">
            <div class="idx" :class="{ done: o.status === 'completed' }">{{ o.status === 'completed' ? '✓' : i + 1 }}</div>
            <div class="stop-body">
              <div class="stop-top">
                <b>{{ o.contact_name }}</b>
                <span class="muted small">{{ o.contact_phone }}</span>
                <span class="spacer" />
                <el-tag size="small" :type="orderStatusType(o.status)">{{ o.status_text }}</el-tag>
              </div>
              <div class="muted small">{{ o.address }}</div>
              <div class="small">{{ o.items.map((x) => `${x.name}×${x.qty}`).join('，') }}</div>
              <div v-if="o.sign.type" class="small sign-info">
                <el-icon><Select /></el-icon>
                {{ o.sign.type === 'paper' ? '纸质签收单' : '电子签名' }} · {{ o.sign.signer_name }} · {{ o.completed_at }}
              </div>
              <div v-else-if="o.sign.customer_sign" class="small sign-info blue">客户已签字，待司机确认</div>
            </div>
          </div>
        </div>

        <div class="section-label">运输轨迹</div>
        <el-timeline>
          <el-timeline-item
            v-for="(t, i) in cur.tracks"
            :key="i"
            :timestamp="t.time"
            :type="i === 0 ? 'primary' : ''"
            :hollow="i !== 0"
          >
            {{ t.text }}
          </el-timeline-item>
        </el-timeline>
      </div>
    </el-drawer>

    <ShipmentDialog v-model="shipDialog" @created="onCreated" />
    <OrderDrawer v-model="orderDrawer" :order-id="orderId" @changed="refreshCur" />
  </div>
</template>

<script setup>
import { computed, inject, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import axios from 'axios'
import { auth, get, openWithToken, post } from '@/api'
import OrderDrawer from '@/components/OrderDrawer.vue'
import ShipmentDialog from '@/components/ShipmentDialog.vue'
import TrackMap, { TMAP_KEY } from '@/components/TrackMap.vue'
import { SHIP_STATUS, orderStatusType, shipStatusType } from '@/utils'

const refreshBadges = inject('refreshBadges', () => {})
const statusOptions = [{ label: '全部', value: '' }, ...SHIP_STATUS.map((s) => ({ label: s.label, value: s.value }))]
const q = reactive({ status: '', keyword: '', page: 1, size: 20 })
const rows = ref([])
const total = ref(0)
const loading = ref(false)
const drawer = ref(false)
const cur = ref(null)
const qrUrl = ref('')
const shipDialog = ref(false)
const orderDrawer = ref(false)
const orderId = ref(0)

const mapUrl = computed(() =>
  cur.value ? `https://uri.amap.com/marker?position=${cur.value.last_lng},${cur.value.last_lat}&name=${encodeURIComponent('司机位置')}&coordinate=gaode` : '',
)
const moving = computed(() => cur.value && ['departed', 'in_transit'].includes(cur.value.status))
const mapStops = computed(() =>
  cur.value.orders
    .filter((o) => o.status !== 'cancelled')
    .map((o, i) => ({ lat: o.lat, lng: o.lng, label: `${i + 1} ${o.contact_name}`, done: o.status === 'completed' })),
)
const driverPos = computed(() => {
  const s = cur.value
  if (!moving.value || s.last_lat == null) return null
  return { lat: s.last_lat, lng: s.last_lng, label: `${s.plate_no || s.driver_name} · ${s.last_located_at.slice(11)}` }
})

// 抽屉打开且运输中时，每 30 秒刷新司机位置
let timer = null
watch([drawer, moving], ([open, mv]) => {
  clearInterval(timer)
  if (open && mv) timer = setInterval(() => refreshCur().catch(() => {}), 30000)
})
onUnmounted(() => clearInterval(timer))

async function load() {
  loading.value = true
  try {
    const res = await get('/admin/shipments', q)
    rows.value = res.items
    total.value = res.total
  } finally {
    loading.value = false
  }
}

function search() {
  q.page = 1
  load()
}

// 小程序码图片需要带登录令牌，用 blob 方式加载
async function loadQr(id) {
  if (qrUrl.value) URL.revokeObjectURL(qrUrl.value)
  qrUrl.value = ''
  const res = await axios.get(`/api/admin/shipments/${id}/qrcode`, {
    responseType: 'blob',
    headers: { Authorization: `Bearer ${auth.token}` },
  })
  qrUrl.value = URL.createObjectURL(res.data)
}

function openDetail(row) {
  cur.value = row
  drawer.value = true
  loadQr(row.id).catch(() => ElMessage.error('小程序码生成失败'))
  // 列表数据不含轨迹，取一次详情
  get(`/admin/shipments/${row.id}`).then((d) => cur.value?.id === d.id && (cur.value = d))
}

async function refreshCur() {
  load()
  if (cur.value) cur.value = await get(`/admin/shipments/${cur.value.id}`)
}

function print(row) {
  openWithToken(`/admin/shipments/${row.id}/print`)
}

function downloadQr() {
  const a = document.createElement('a')
  a.href = qrUrl.value
  a.download = `发货单${cur.value.shipment_no}.png`
  a.click()
}

async function resetDriver() {
  await ElMessageBox.confirm('清空当前接单司机，让正确的司机重新扫码接单？', '重置司机', { confirmButtonText: '重置', cancelButtonText: '取消', type: 'warning' })
  cur.value = await post(`/admin/shipments/${cur.value.id}/reset-driver`)
  ElMessage.success('已重置')
  load()
}

function openOrder(id) {
  orderId.value = id
  orderDrawer.value = true
}

function onCreated() {
  load()
  refreshBadges()
}

onMounted(load)
</script>

<style scoped lang="scss">
.small {
  font-size: 12px;
}

.ellipsis {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.progress {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 4px;
}

.progress .el-progress {
  width: 110px;
}

.head-card {
  display: flex;
  gap: 18px;
  padding: 16px;
  border-radius: 14px;
  background: #f7f7f9;
}

.qr-box {
  width: 132px;
  height: 132px;
  flex-shrink: 0;
  padding: 8px;
  border-radius: 12px;
  background: #fff;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.06);
}

.qr-box img {
  width: 100%;
  height: 100%;
}

.qr-loading {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--label-2);
}

.head-info {
  flex: 1;
  min-width: 0;
}

.head-line {
  margin-top: 8px;
}

.head-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.head-actions .el-button {
  margin: 0;
}

.loc {
  margin-top: 12px;
}

.loc a {
  margin-left: 8px;
}

.map {
  margin-top: 12px;
}

.stops {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.stop {
  display: flex;
  gap: 12px;
  padding: 12px;
  border-radius: 12px;
  background: #f7f7f9;
  cursor: pointer;
  transition: background 0.2s;
}

.stop:hover {
  background: #fff4e6;
}

.idx {
  width: 26px;
  height: 26px;
  flex-shrink: 0;
  border-radius: 50%;
  background: #ffeacc;
  color: #e07f00;
  font-size: 13px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
}

.idx.done {
  background: #e3f7e8;
  color: #248a3d;
}

.stop-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.stop-top {
  display: flex;
  align-items: center;
  gap: 8px;
}

.spacer {
  flex: 1;
}

.sign-info {
  display: flex;
  align-items: center;
  gap: 4px;
  color: #248a3d;
}

.sign-info.blue {
  color: #007aff;
}

:deep(.el-table__row) {
  cursor: pointer;
}
</style>
