/**
 * Sidebar Navigation Component
 */
import { useState } from 'react'
import { NavLink } from 'react-router-dom'
import { useAuthStore } from '@/store/authStore'
import { useBusinessStore } from '@/store/businessStore'
import {
  LayoutDashboard,
  Calendar,
  Users,
  ClipboardList,
  Clock,
  CalendarClock,
  LogOut,
  Settings,
  Plus,
} from 'lucide-react'
import { cn } from '@/utils/cn'
import BrandMark from '@/components/BrandMark'

const navigation = [
  { name: 'Dashboard', href: '/dashboard', icon: LayoutDashboard },
  { name: 'Calendario', href: '/calendar', icon: Calendar },
  { name: 'Citas', href: '/appointments', icon: Clock },
  { name: 'Clientes', href: '/customers', icon: Users },
  { name: 'Servicios', href: '/services', icon: ClipboardList },
  { name: 'Horarios', href: '/schedule', icon: CalendarClock },
  { name: 'Configuración', href: '/settings', icon: Settings },
]

export default function Sidebar({ onItemClick }: { onItemClick?: () => void }) {
  const { user, logout } = useAuthStore()
  const { businesses, businessTotal, businessOffset, fetchBusinesses, currentBusiness, setCurrentBusiness } = useBusinessStore()
  const [businessQuery, setBusinessQuery] = useState('')
  const activeBusinesses = businesses.filter((business) => business.is_active)
  // Older persisted Zustand snapshots predate businessTotal.
  const visibleBusinessTotal = Math.max(businessTotal || 0, businesses.length)

  const handleLogout = async () => {
    await logout()
    window.location.href = '/login'
  }

  return (
    <div className="flex flex-col h-full w-full bg-card text-card-foreground">
      {/* Logo */}
      <div className="flex items-center h-16 px-6 border-b border-border/40">
        <BrandMark size={40} className="mr-3 rounded-lg" />
        <span className="text-lg font-bold tracking-tight">SmartBooking</span>
      </div>

      {/* Business Selector */}
      {currentBusiness && (
        <div className="px-4 py-4 mx-2 mt-2 bg-muted/30 rounded-lg border border-border/20 space-y-3">
          {visibleBusinessTotal > 1 ? (
            <label className="block space-y-2">
              <span className="text-xs text-muted-foreground uppercase tracking-wider font-semibold">Negocio actual</span>
              <input
                aria-label="Buscar negocio"
                value={businessQuery}
                onChange={(event) => {
                  const query = event.target.value
                  setBusinessQuery(query)
                  void fetchBusinesses(0, query || undefined)
                }}
                placeholder="Buscar negocio"
                className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm"
              />
              <select
                aria-label="Negocio actual"
                value={currentBusiness.id}
                onChange={(event) => {
                  const selected = activeBusinesses.find((business) => business.id === Number(event.target.value))
                  if (selected) setCurrentBusiness(selected)
                }}
                className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm"
              >
                {currentBusiness && !activeBusinesses.some((business) => business.id === currentBusiness.id) && (
                  <option value={currentBusiness.id}>{currentBusiness.name}</option>
                )}
                {activeBusinesses.map((business) => (
                  <option key={business.id} value={business.id}>{business.name}</option>
                ))}
              </select>
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span>{businesses.length ? businessOffset + 1 : 0}–{Math.min(businessOffset + businesses.length, visibleBusinessTotal)} de {visibleBusinessTotal}</span>
                <span className="flex gap-2">
                  <button type="button" aria-label="Negocios anteriores" disabled={businessOffset <= 0} onClick={() => void fetchBusinesses(Math.max(0, businessOffset - 50), businessQuery || undefined)}>‹</button>
                  <button type="button" aria-label="Más negocios" disabled={businessOffset + businesses.length >= visibleBusinessTotal} onClick={() => void fetchBusinesses(businessOffset + 50, businessQuery || undefined)}>›</button>
                </span>
              </div>
            </label>
          ) : (
            <>
              <div className="text-xs text-muted-foreground uppercase tracking-wider font-semibold">Negocio actual</div>
              <div className="font-medium truncate text-sm">{currentBusiness.name}</div>
            </>
          )}
          <NavLink
            to="/businesses/new"
            onClick={onItemClick}
            className="inline-flex items-center gap-2 text-sm font-medium text-primary hover:underline"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            Agregar negocio
          </NavLink>
        </div>
      )}

      {/* Navigation */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {navigation.map((item) => (
          <NavLink
            key={item.name}
            to={item.href}
            onClick={onItemClick}
            className={({ isActive }) =>
              cn(
                'flex items-center px-3 py-2.5 text-sm font-medium rounded-lg transition-all duration-200 group',
                isActive
                  ? 'bg-primary/10 text-primary shadow-sm'
                  : 'text-muted-foreground hover:bg-accent hover:text-foreground'
              )
            }
          >
            <item.icon className={cn("w-5 h-5 mr-3 transition-colors", ({ isActive }: { isActive: boolean }) => isActive ? 'text-primary' : 'text-muted-foreground group-hover:text-foreground')} />
            {item.name}
          </NavLink>
        ))}
      </nav>

      {/* User Section */}
      <div className="p-4 border-t border-border/40">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className="w-9 h-9 bg-primary/20 text-primary rounded-full flex items-center justify-center ring-2 ring-background">
              <span className="text-sm font-bold">
                {user?.name?.charAt(0).toUpperCase()}
              </span>
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium truncate">{user?.name}</p>
              <p className="text-xs text-muted-foreground truncate">{user?.email}</p>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="p-2 text-muted-foreground hover:text-destructive hover:bg-destructive/10 rounded-lg transition-colors"
            title="Cerrar sesión"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>

    </div>
  )
}
