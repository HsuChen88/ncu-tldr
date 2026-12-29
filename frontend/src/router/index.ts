import type { RouteRecordRaw } from 'vue-router'
import { createRouter, createWebHistory } from 'vue-router'
import CourseDetailView from '../views/CourseDetailView.vue'
import HomeView from '../views/HomeView.vue'

declare module 'vue-router' {
  interface RouteMeta {
    requiresAuth?: boolean
    requiresAdmin?: boolean
  }
}

const routes: RouteRecordRaw[] = [
  {
    path: '/posts',
    name: 'posts',
    // Forum temporarily disabled; keep named routes for existing links.
    redirect: { name: 'home' },
  },
  {
    path: '/posts/new',
    name: 'post-new',
    // Forum temporarily disabled; keep named routes for existing links.
    redirect: { name: 'home' },
  },
  {
    path: '/posts/:id',
    name: 'post-detail',
    // Forum temporarily disabled; keep named routes for existing links.
    redirect: { name: 'home' },
  },
  {
    path: '/',
    name: 'home',
    component: HomeView,
  },
  {
    path: '/course/:id',
    name: 'course-detail',
    component: CourseDetailView,
    props: true,
  },
  {
    path: '/wishlist',
    name: 'wishlist',
    component: () => import('../views/WishlistView.vue'),
  },
  {
    path: '/login',
    name: 'login',
    component: () => import('../views/LoginView.vue'),
  },
  {
    path: '/register',
    name: 'register',
    component: () => import('../views/RegisterView.vue'),
  },
  {
    path: '/my-reviews',
    name: 'my-reviews',
    component: () => import('../views/MyReviewsView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/my-level',
    name: 'my-level',
    component: () => import('../views/PointsShopView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/about',
    name: 'about',
    component: () => import('../views/AboutView.vue'),
  },
  {
    path: '/admin-console',
    name: 'admin-console',
    component: () => import('../views/AdminConsoleView.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/maintenance',
    name: 'maintenance',
    component: () => import('../views/MaintenanceView.vue'),
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('../views/NotFoundView.vue'),
  },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior(_to, _from, savedPosition) {
    if (savedPosition)
      return savedPosition
    else
      return { top: 0 }
  },
})

router.beforeEach(async (to) => {
  const { getMaintenanceStatus } = await import('@/api/admin')
  const { useAuthStore } = await import('@/stores/useAuthStore')
  const auth = useAuthStore()

  await auth.hydrateFromStorage()

  // The public status endpoint is always available, including while maintenance is active.
  // Let administrators reach every route so they can verify and end maintenance.
  if (to.name !== 'login' && !auth.isAdmin) {
    try {
      const maintenance = await getMaintenanceStatus()
      if (maintenance.active && to.name !== 'maintenance')
        return { name: 'maintenance' }
      if (!maintenance.active && to.name === 'maintenance')
        return { name: 'home' }
    }
    catch {
      // API requests remain protected by the backend even if this status check fails.
    }
  }

  if (to.name === 'maintenance' && auth.isAdmin)
    return { name: 'admin-console' }

  if (!to.meta.requiresAuth && !to.meta.requiresAdmin)
    return true

  if (!auth.isLoggedIn)
    return { name: 'login', query: { redirect: to.fullPath } }

  // Non-admins get the 404 page rather than a redirect that confirms the route exists.
  if (to.meta.requiresAdmin && !auth.isAdmin)
    return { name: 'not-found', params: { pathMatch: to.path.slice(1).split('/') } }

  return true
})

export default router
