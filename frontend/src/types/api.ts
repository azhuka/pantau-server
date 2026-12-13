export type TabName = 'dashboard' | 'incidents' | 'assets' | 'audit' | 'settings'

export interface UserPermissions {
  can_audit?: boolean
  can_manage_users?: boolean
  can_manage_viewers?: boolean
  [key: string]: unknown
}

export interface User {
  id: number
  username: string
  role?: string
  is_master_admin?: boolean
  is_viewer?: boolean
  permissions?: UserPermissions
}

export interface ServerItem {
  id: number
  hostname: string
  ip_address: string
  group_name?: string
  is_online?: boolean
  is_maintenance?: boolean
  is_proxmox_ha?: boolean
  [key: string]: unknown
}

export interface ProblemItem {
  id: number
  server_id?: number | null
  hostname?: string
  key: string
  severity: string
  message: string
  is_active: boolean | number
  is_ignored?: boolean | number
  started_at?: string
  resolved_at?: string | null
  [key: string]: unknown
}

export interface WorkspaceOpenPayload {
  server_id?: number
  id?: number
  tool?: string
  tab?: string
  problem?: ProblemItem
}

export interface OperatorMessageItem {
  id: number
  source_type: 'early_warning' | 'incident' | string
  priority: 'important' | 'normal' | string
  asset_type: 'server' | 'endpoint' | 'network_device' | string
  asset_id: number | null
  asset_name: string
  title: string
  summary: string
  recommendation?: string | null
  workspace_tab?: string | null
  status: 'active' | 'dismissed' | 'resolved' | string
  is_read: boolean
  read_by?: string | null
  created_at?: string | null
}

export interface MessagePopupItem {
  id: number
  priority: 'important' | 'normal'
  label: string
}
