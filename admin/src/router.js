import { createRouter, createWebHashHistory } from 'vue-router'
import { auth } from './api'
import Layout from './layout/Layout.vue'

// roles：可见角色，默认员工和管理员；仓管员只能看到仓储库存
const STAFF = ['staff', 'admin']
export const menus = [
  { path: '/dashboard', name: 'dashboard', title: '首页看板', icon: 'DataBoard', component: () => import('./views/Dashboard.vue'), roles: STAFF },
  { path: '/orders', name: 'orders', title: '订单管理', icon: 'Tickets', component: () => import('./views/Orders.vue'), roles: STAFF },
  { path: '/production', name: 'production', title: '生产汇总', icon: 'Bowl', component: () => import('./views/Production.vue'), roles: STAFF },
  { path: '/shipments', name: 'shipments', title: '发货管理', icon: 'Van', component: () => import('./views/Shipments.vue'), roles: STAFF },
  { path: '/finance', name: 'finance', title: '财务对账', icon: 'Wallet', component: () => import('./views/Finance.vue'), roles: STAFF },
  { path: '/products', name: 'products', title: '商品管理', icon: 'Goods', component: () => import('./views/Products.vue'), roles: STAFF },
  { path: '/inventory', name: 'inventory', title: '仓储库存', icon: 'Box', component: () => import('./views/Inventory.vue'), roles: [...STAFF, 'warehouse'] },
  { path: '/customers', name: 'customers', title: '客户管理', icon: 'User', component: () => import('./views/Customers.vue'), roles: STAFF },
  { path: '/levels', name: 'levels', title: '会员等级', icon: 'Medal', component: () => import('./views/Levels.vue'), roles: STAFF },
  { path: '/screen-settings', name: 'screen-settings', title: '大屏设置', icon: 'Monitor', component: () => import('./views/ScreenSettings.vue'), roles: ['admin'] },
  { path: '/staff', name: 'staff', title: '员工账号', icon: 'Avatar', component: () => import('./views/Staff.vue'), roles: ['admin'] },
]

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/login', name: 'login', component: () => import('./views/Login.vue'), meta: { public: true } },
    // 车间大屏：全屏、不套后台框架，用链接里的 key 鉴权，不需要登录
    { path: '/screen', name: 'screen', component: () => import('./views/Screen.vue'), meta: { public: true, title: '车间大屏' } },
    {
      path: '/',
      component: Layout,
      redirect: '/dashboard',
      children: menus.map((m) => ({ path: m.path, name: m.name, component: m.component, meta: { title: m.title, roles: m.roles } })),
    },
    { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
  ],
})

router.beforeEach((to) => {
  if (!to.meta.public && !localStorage.getItem('mxw_admin_token')) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  // 没有权限的页面跳到该角色能看的第一个菜单（仓管员登录后直接进入仓储库存）
  const role = auth.user?.role
  if (to.meta.roles && role && !to.meta.roles.includes(role)) {
    const first = menus.find((m) => m.roles.includes(role))
    if (first && first.path !== to.path) return first.path
  }
  if (to.meta.title) document.title = `${to.meta.title} · 馒小皖管理后台`
})

export default router
