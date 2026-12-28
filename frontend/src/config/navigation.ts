import type { TabName, User } from '../types/api'

export interface NavItemConfig {
  id: TabName
  path: string
  labelKey: string
  hotkey: string
  requiresPermission?: (user: User | null | undefined) => boolean
}

/**
 * Single source of truth for primary SPA navigation, routes, hotkeys, and RBAC visibility.
 */
export const PRIMARY_NAV_ITEMS: readonly NavItemConfig[] = [
  {
    id: 'dashboard',
    path: '/',
    labelKey: 'nav_dashboard',
    hotkey: '1',
  },
  {
    id: 'incidents',
    path: '/incidents',
    labelKey: 'nav_incidents',
    hotkey: '2',
  },
  {
    id: 'assets',
    path: '/assets',
    labelKey: 'nav_assets',
    hotkey: '3',
  },
  {
    id: 'audit',
    path: '/audit',
    labelKey: 'nav_audit',
    hotkey: '4',
    requiresPermission: (user) => Boolean(user?.is_master_admin || user?.permissions?.can_audit),
  },
  {
    id: 'settings',
    path: '/settings',
    labelKey: 'nav_settings',
    hotkey: '5',
    requiresPermission: (user) =>
      Boolean(
        user?.is_master_admin ||
          user?.permissions?.can_manage_users ||
          user?.permissions?.can_manage_viewers
      ),
  },
] as const

export const NAV_HOTKEY_MAP: Readonly<Record<string, TabName>> = Object.freeze(
  PRIMARY_NAV_ITEMS.reduce<Record<string, TabName>>((acc, item) => {
    acc[item.hotkey] = item.id
    return acc
  }, {})
)

export const LEGACY_HASH_TABS: readonly TabName[] = Object.freeze(
  PRIMARY_NAV_ITEMS.filter((item) => item.id !== 'dashboard').map((item) => item.id)
)

export function canAccessNavItem(item: NavItemConfig, user: User | null | undefined): boolean {
  if (!item.requiresPermission) return true
  return item.requiresPermission(user)
}

export function getVisibleNavItems(user: User | null | undefined): NavItemConfig[] {
  return PRIMARY_NAV_ITEMS.filter((item) => canAccessNavItem(item, user))
}
