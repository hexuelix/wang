<script>
import { useUserStore } from '@/store/user'
import { useCartStore } from '@/store/cart'

export default {
  onLaunch() {
    const user = useUserStore()
    user.init().then(() => useCartStore().refresh()).catch(() => {})
  },
}
</script>

<style lang="scss">
/* ===== 全局 iOS 风格样式 ===== */
page {
  background: $bg-grouped;
  color: $label;
  font-size: 30rpx;
  line-height: 1.4;
  font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Text', 'PingFang SC', 'Helvetica Neue', 'Microsoft YaHei', sans-serif;
  -webkit-font-smoothing: antialiased;
}

view, text, input, textarea, button {
  box-sizing: border-box;
}

button::after {
  border: none;
}

/* 页面淡入，切换更平滑。只用 opacity：transform 会让页面内 position: fixed 的底栏错位 */
.page {
  min-height: 100vh;
  padding-bottom: calc(40rpx + env(safe-area-inset-bottom));
  animation: page-in 0.35s $ease both;
}

.page.has-bar {
  padding-bottom: calc(180rpx + env(safe-area-inset-bottom));
}

@keyframes page-in {
  from { opacity: 0; }
  to { opacity: 1; }
}

@keyframes fade-up {
  from { opacity: 0; transform: translateY(24rpx); }
  to { opacity: 1; transform: none; }
}

.fade-up {
  animation: fade-up 0.45s $ease both;
}

/* 分组列表（Inset Grouped） */
.section-title {
  padding: 0 64rpx 14rpx;
  font-size: 26rpx;
  color: $label-2;
}

.section-footer {
  padding: 14rpx 64rpx 0;
  font-size: 24rpx;
  color: $label-2;
  line-height: 1.5;
}

.group {
  margin: 0 32rpx 48rpx;
  background: $bg-card;
  border-radius: $radius;
  overflow: hidden;
}

.group.no-gap {
  margin-bottom: 0;
}

.cell {
  position: relative;
  display: flex;
  align-items: center;
  min-height: 92rpx;
  padding: 22rpx 32rpx;
  background: $bg-card;
  transition: background 0.2s;
}

.cell + .cell::before,
.hairline-top::before {
  content: '';
  position: absolute;
  left: 32rpx;
  right: 0;
  top: 0;
  height: 1px;
  background: $separator;
  transform: scaleY(0.5);
  transform-origin: 0 0;
}

.cell .cell-icon {
  width: 58rpx;
  height: 58rpx;
  border-radius: 14rpx;
  margin-right: 24rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 30rpx;
  flex-shrink: 0;
}

.cell .cell-title {
  flex: 1;
  font-size: 32rpx;
}

.cell .cell-value {
  color: $label-2;
  font-size: 30rpx;
  text-align: right;
  margin-left: 20rpx;
}

.cell input,
.cell .input {
  flex: 1;
  font-size: 32rpx;
  text-align: right;
}

.cell .cell-label {
  width: 170rpx;
  font-size: 32rpx;
  flex-shrink: 0;
}

.cell .cell-label + input,
.cell .cell-label + .input {
  text-align: left;
}

.chevron {
  width: 16rpx;
  height: 16rpx;
  margin-left: 16rpx;
  border-top: 4rpx solid $label-3;
  border-right: 4rpx solid $label-3;
  transform: rotate(45deg);
  flex-shrink: 0;
}

.placeholder {
  color: $label-3;
}

/* 按下反馈 */
.pressed {
  opacity: 0.55;
}

.cell-pressed {
  background: #e5e5ea !important;
}

.scale-pressed {
  transform: scale(0.97);
  opacity: 0.85;
}

/* 按钮 */
.btn {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100rpx;
  padding: 0 40rpx;
  border-radius: 24rpx;
  font-size: 34rpx;
  font-weight: 600;
  background: $tint;
  color: #fff;
  transition: transform 0.15s, opacity 0.15s;
}

.btn.secondary {
  background: $tint-light;
  color: $tint;
}

.btn.gray {
  background: $fill;
  color: $label;
}

.btn.danger {
  background: rgba(255, 59, 48, 0.12);
  color: $red;
}

.btn.dark {
  background: #1c1c1e;
  color: #fff;
}

.btn.small {
  height: 64rpx;
  padding: 0 28rpx;
  border-radius: 32rpx;
  font-size: 28rpx;
}

.btn.disabled {
  opacity: 0.4;
}

.btn.block {
  margin: 0 32rpx;
}

/* 卡片 */
.card {
  margin: 0 32rpx 24rpx;
  padding: 32rpx;
  background: $bg-card;
  border-radius: $radius-lg;
}

/* 底部操作栏（毛玻璃） */
.bottom-bar {
  position: fixed;
  left: 0;
  right: 0;
  /* H5 的 tab 页需要避开 tabBar，小程序里该变量为 0 */
  bottom: var(--window-bottom, 0);
  z-index: 50;
  display: flex;
  align-items: center;
  gap: 20rpx;
  padding: 20rpx 32rpx calc(20rpx + env(safe-area-inset-bottom));
  background: rgba(249, 249, 249, 0.86);
  backdrop-filter: saturate(180%) blur(40rpx);
  -webkit-backdrop-filter: saturate(180%) blur(40rpx);
}

.bottom-bar::before {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  top: 0;
  height: 1px;
  background: $separator;
  transform: scaleY(0.5);
}

/* 标签 */
.tag {
  display: inline-flex;
  align-items: center;
  height: 40rpx;
  padding: 0 14rpx;
  border-radius: 10rpx;
  font-size: 22rpx;
  font-weight: 500;
  background: $fill;
  color: $label-2;
}

.tag.tint { background: $tint-light; color: $tint; }
.tag.green { background: rgba(52, 199, 89, 0.14); color: #248a3d; }
.tag.blue { background: rgba(0, 122, 255, 0.12); color: $blue; }
.tag.red { background: rgba(255, 59, 48, 0.12); color: $red; }

/* 金额 */
.price {
  font-weight: 600;
  color: $label;
  font-variant-numeric: tabular-nums;
}

.price .yen {
  font-size: 0.7em;
  margin-right: 2rpx;
}

.muted { color: $label-2; }
.small { font-size: 26rpx; }
.bold { font-weight: 600; }
.tint-text { color: $tint; }
.red-text { color: $red; }
.green-text { color: $green; }

.row { display: flex; align-items: center; }
.between { display: flex; align-items: center; justify-content: space-between; }
.flex1 { flex: 1; min-width: 0; }
.ellipsis { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* 输入框 */
.textarea {
  width: 100%;
  min-height: 160rpx;
  font-size: 30rpx;
  line-height: 1.5;
}

/* 空状态 */
.empty {
  padding: 160rpx 0;
  text-align: center;
  color: $label-2;
}

.empty .empty-icon {
  font-size: 110rpx;
  margin-bottom: 24rpx;
}

.empty .empty-title {
  font-size: 34rpx;
  font-weight: 600;
  color: $label;
  margin-bottom: 12rpx;
}
</style>
