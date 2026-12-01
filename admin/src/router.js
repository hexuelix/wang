import { createRouter, createWebHashHistory } from 'vue-router'
import Layout from './layout/Layout.vue'

export const menus = [
  { path: '/dashboard', name: 'dashboard', title: '首页看板', icon: 'DataBoard', component: () => import('./views/Dashboard.vue') },
  { path: '/orders', name: 'orders', title: '订单管理', icon: 'Tickets', component: () => import('./views/Orders.vue') },
  { path: '/production', name: 'production', title: '生产汇总', icon: 'Bowl', component: () => import('./views/Production.vue') },
  { path: '/shipments', name: 'shipments', title: '发货管理', icon: 'Van', component: () => import('./views/Shipments.vue') },
  { path: '/products', name: 'products', title: '商品管理', icon: 'Goods', component: () => import('./views/Products.vue') },
  { path: '/customers', name: 'customers', title: '客户管理', icon: 'User', component: () => import('./views/Customers.vue') },
  { path: '/levels', name: 'levels', title: '会员等级', icon: 'Medal', component: () => import('./views/Levels.vue') },
  { path: '/staff', name: 'staff', title: '员工账号', icon: 'Avatar', component: () => import('./views/Staff.vue'), admin: true },
]

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/login', name: 'login', component: () => import('./views/Login.vue'), meta: { public: true } },
    {
      path: '/',
      component: Layout,
      redirect: '/dashboard',
      children: menus.map((m) => ({ path: m.path, name: m.name, component: m.component, meta: { title: m.title } })),
    },
    { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
  ],
})

router.beforeEach((to) => {
  if (!to.meta.public && !localStorage.getItem('mxw_admin_token')) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.meta.title) document.title = `${to.meta.title} · 馒小皖管理后台`
})

export default router
