import { useEffect, useState } from 'react'
import { Building2, Save } from 'lucide-react'
import { toast } from 'sonner'
import { Button, Card, CardContent, CardHeader, CardTitle, EmptyState, Input } from '@/components/ui'
import { formatDateInZone, formatTimeInZone } from '@/utils/formatters'
import { ownerTravelAPI } from '@/services/api'
import { useBusinessStore } from '@/store/businessStore'

export default function BusinessSettings() {
  const { currentBusiness, updateBusiness } = useBusinessStore()
  const [isSaving, setIsSaving] = useState(false)
  const [isSavingTravel, setIsSavingTravel] = useState(false)
  const [travelMinutes, setTravelMinutes] = useState('')
  const [travelImpact, setTravelImpact] = useState<Array<Record<string, unknown>>>([])
  const [addressReview, setAddressReview] = useState<Array<{
    id: number; date: string; service_name?: string | null; address?: string | null; location_source: string
  }>>([])
  const [addressDecisions, setAddressDecisions] = useState<Record<number, string>>({})
  const [formData, setFormData] = useState({
    name: '',
    phone: '',
    description: '',
    address: '',
    minNoticeHours: '',
    maxAdvanceDays: '',
    startIncrementMinutes: '15',
  })

  useEffect(() => {
    if (!currentBusiness) return
    setFormData({
      name: currentBusiness.name || '',
      phone: currentBusiness.phone || '',
      description: currentBusiness.description || '',
      address: currentBusiness.address || '',
      minNoticeHours: currentBusiness.min_booking_notice_minutes == null
        ? '' : String(currentBusiness.min_booking_notice_minutes / 60),
      maxAdvanceDays: currentBusiness.max_booking_advance_days == null
        ? '' : String(currentBusiness.max_booking_advance_days),
      startIncrementMinutes: String(currentBusiness.appointment_start_increment_minutes || 15),
    })
  }, [currentBusiness])

  useEffect(() => {
    if (!currentBusiness) {
      setTravelMinutes('')
      return
    }
    let active = true
    ownerTravelAPI.get().then((data) => {
      if (active) setTravelMinutes(data.travel_minutes == null ? '' : String(data.travel_minutes))
    }).catch(() => {
      if (active) toast.error('No se pudo consultar el tiempo de traslado del dueño')
    })
    return () => { active = false }
  }, [currentBusiness?.id])

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault()
    if (!currentBusiness) return

    if (!formData.name.trim()) {
      toast.error('El nombre del negocio es obligatorio')
      return
    }
    const minNoticeHours = formData.minNoticeHours === '' ? null : Number(formData.minNoticeHours)
    const maxAdvanceDays = formData.maxAdvanceDays === '' ? null : Number(formData.maxAdvanceDays)
    const startIncrementMinutes = Number(formData.startIncrementMinutes)
    if (minNoticeHours !== null && (!Number.isFinite(minNoticeHours) || minNoticeHours < 0)) {
      toast.error('La antelación mínima debe ser cero o más horas')
      return
    }
    if (maxAdvanceDays !== null && (!Number.isInteger(maxAdvanceDays) || maxAdvanceDays < 1)) {
      toast.error('El máximo debe ser al menos un día completo')
      return
    }
    if (!Number.isInteger(startIncrementMinutes) || startIncrementMinutes < 1) {
      toast.error('El incremento de inicio debe ser al menos 1 minuto')
      return
    }

    setIsSaving(true)
    try {
      await updateBusiness(currentBusiness.id, {
        name: formData.name.trim(),
        phone: formData.phone.trim(),
        description: formData.description.trim() || undefined,
        address: formData.address.trim() || undefined,
        min_booking_notice_minutes: minNoticeHours === null ? null : Math.round(minNoticeHours * 60),
        max_booking_advance_days: maxAdvanceDays,
        appointment_start_increment_minutes: startIncrementMinutes,
      }, addressReview.length ? addressDecisions : undefined)
      const updatedLocations = Object.values(addressDecisions).filter((choice) => choice === 'use_new_address').length
      setAddressReview([])
      setAddressDecisions({})
      toast.success(updatedLocations ? 'Negocio actualizado. Contacta manualmente a los clientes de citas cuya dirección cambió.' : 'Negocio actualizado correctamente')
    } catch (error) {
      console.error('Error updating business:', error)
      const detail = (error as any)?.response?.data?.detail
      if (detail?.reason === 'address_review_required' && Array.isArray(detail.appointments)) {
        setAddressReview(detail.appointments)
        setAddressDecisions(Object.fromEntries(detail.appointments.map((item: { id: number }) => [item.id, ''])))
        toast.error(detail.message || 'Revisa cada cita antes de cambiar la dirección')
      } else if (detail?.reason === 'address_review_required') {
        toast.error(detail.message || 'La lista de citas cambió. Guarda nuevamente para revisarla.')
      } else {
        toast.error(typeof detail === 'string' ? detail : 'No se pudo actualizar el negocio')
      }
    } finally {
      setIsSaving(false)
    }
  }

  const handleTravelSubmit = async (event: React.FormEvent) => {
    event.preventDefault()
    const minutes = travelMinutes === '' ? null : Number(travelMinutes)
    if (minutes !== null && (!Number.isInteger(minutes) || minutes < 0)) {
      toast.error('El traslado debe ser un número entero de minutos, desde cero')
      return
    }
    setIsSavingTravel(true)
    setTravelImpact([])
    try {
      const result = await ownerTravelAPI.update(minutes)
      setTravelMinutes(result.travel_minutes == null ? '' : String(result.travel_minutes))
      toast.success('Tiempo de traslado actualizado')
    } catch (error: any) {
      const detail = error?.response?.data?.detail
      if (detail?.reason === 'travel_margin_conflicts') {
        setTravelImpact(Array.isArray(detail.affected_pairs) ? detail.affected_pairs : [])
        toast.error(detail.message || 'Resuelve las citas indicadas antes de cambiar el margen')
      } else {
        toast.error(typeof detail === 'string' ? detail : 'No se pudo actualizar el tiempo de traslado')
      }
    } finally {
      setIsSavingTravel(false)
    }
  }

  if (!currentBusiness) {
    return (
      <div className="p-6 max-w-2xl">
        <EmptyState
          icon={<Building2 className="h-6 w-6" />}
          title="Crea un negocio primero"
          description="Cuando tengas un negocio activo, podrás editar sus datos desde aquí."
        />
      </div>
    )
  }

  return (
    <div className="p-6 max-w-3xl space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-foreground">Configuración</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Actualiza la información principal que verán tus clientes.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Building2 className="h-5 w-5 text-primary" />
            Datos del negocio
          </CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-5">
            <div className="grid gap-4 md:grid-cols-2">
              <Input
                label="Nombre"
                value={formData.name}
                onChange={(event) => setFormData({ ...formData, name: event.target.value })}
                placeholder="Nombre del negocio"
              />
              <Input
                label="Teléfono"
                value={formData.phone}
                onChange={(event) => setFormData({ ...formData, phone: event.target.value })}
                placeholder="+1 809 000 0000"
              />
            </div>

            <div>
              <label className="block text-sm font-semibold text-foreground mb-2">
                Dirección
              </label>
              <textarea
                value={formData.address}
                onChange={(event) => setFormData({ ...formData, address: event.target.value })}
                rows={2}
                className="w-full rounded-lg border-2 border-input bg-background px-4 py-3 text-sm transition-all duration-200 placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/20 focus-visible:border-primary hover:border-primary/40"
                placeholder="Dirección física o referencia"
              />
            </div>
            {addressReview.length > 0 && (
              <section role="alert" className="space-y-3 rounded-lg border border-amber-500/40 bg-amber-500/5 p-4">
                <div>
                  <h2 className="font-semibold">Revisa las citas antes de cambiar la dirección</h2>
                  <p className="text-sm text-muted-foreground">Elige por cita si conserva el lugar previo o usa la nueva dirección. Las ubicaciones antiguas no comprobadas deben seguir como no comprobadas o recibir la nueva dirección. No se enviará un aviso automático; contacta manualmente a quienes cambie el lugar.</p>
                </div>
                {addressReview.map((item) => {
                  const unknown = item.location_source === 'legacy_unknown'
                  return (
                    <div key={item.id} className="grid gap-2 rounded border border-border/60 p-3 md:grid-cols-2">
                      <div className="text-sm">
                        <p className="font-medium">Cita #{item.id} · {item.service_name || 'Servicio no comprobado'}</p>
                        <p>{formatDateInZone(item.date, 'PP', currentBusiness.timezone)} · {formatTimeInZone(item.date, currentBusiness.timezone)}</p>
                        <p>{unknown ? 'Dirección previa no comprobada' : (item.address || 'Sin dirección registrada')}</p>
                      </div>
                      <label className="text-sm">
                        Decisión para la cita #{item.id}
                        <select
                          aria-label={`Decisión para la cita #${item.id}`}
                          className="mt-1 w-full rounded border border-input bg-background p-2"
                          value={addressDecisions[item.id] || ''}
                          onChange={(event) => setAddressDecisions({ ...addressDecisions, [item.id]: event.target.value })}
                        >
                          <option value="">Elige una opción</option>
                          {unknown ? <>
                            <option value="keep_unverified">Mantener como no comprobada</option>
                            <option value="use_new_address">Aplicar la nueva dirección</option>
                          </> : <>
                            <option value="keep_previous">Conservar la dirección comunicada</option>
                            <option value="use_new_address">Aplicar la nueva dirección</option>
                          </>}
                        </select>
                      </label>
                    </div>
                  )
                })}
              </section>
            )}

            <div>
              <label className="block text-sm font-semibold text-foreground mb-2">
                Descripción
              </label>
              <textarea
                value={formData.description}
                onChange={(event) => setFormData({ ...formData, description: event.target.value })}
                rows={4}
                className="w-full rounded-lg border-2 border-input bg-background px-4 py-3 text-sm transition-all duration-200 placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/20 focus-visible:border-primary hover:border-primary/40"
                placeholder="Breve descripción para orientar al asistente y a tus clientes"
              />
            </div>

            <section className="space-y-3 rounded-lg border border-border/60 bg-muted/20 p-4">
              <div>
                <h2 className="text-sm font-semibold text-foreground">Cuándo se puede reservar</h2>
                <p className="mt-1 text-xs text-muted-foreground">
                  Déjalo vacío para no imponer un límite inicial. El horario, la disponibilidad y las citas pasadas siempre se respetan.
                </p>
              </div>
              <div className="grid gap-4 md:grid-cols-2">
                <Input
                  label="Antelación mínima (horas)"
                  type="number"
                  min="0"
                  step="0.5"
                  value={formData.minNoticeHours}
                  placeholder="Sin mínimo"
                  onChange={(event) => setFormData({ ...formData, minNoticeHours: event.target.value })}
                />
                <Input
                  label="Máximo de días hacia adelante"
                  type="number"
                  min="1"
                  step="1"
                  value={formData.maxAdvanceDays}
                  placeholder="Sin máximo"
                  onChange={(event) => setFormData({ ...formData, maxAdvanceDays: event.target.value })}
                />
              </div>
              <div className="max-w-sm">
                <Input
                  label="Incremento entre horas de inicio (minutos)"
                  type="number"
                  min="1"
                  step="1"
                  value={formData.startIncrementMinutes}
                  onChange={(event) => setFormData({ ...formData, startIncrementMinutes: event.target.value })}
                />
                <p className="mt-1 text-xs text-muted-foreground">
                  Por ejemplo, 15 ofrece 09:00, 09:15 y 09:30. Solo cambia las opciones de inicio; no el cron de recordatorios.
                </p>
              </div>
            </section>

            <div className="flex justify-end">
              <Button type="submit" isLoading={isSaving}>
                <Save className="h-4 w-4" />
                Guardar cambios
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Traslado entre tus negocios</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleTravelSubmit} className="space-y-4">
            <p className="text-sm text-muted-foreground">
              Se aplica en ambas direcciones cuando una cita termina en un negocio y la siguiente es en otro.
              Debes configurarlo antes de aceptar reservas en una segunda sede. Cero minutos es una elección explícita.
            </p>
            <div className="max-w-sm">
              <Input
                label="Tiempo de traslado (minutos)"
                type="number"
                min="0"
                step="1"
                value={travelMinutes}
                placeholder="Requerido para varias sedes"
                onChange={(event) => setTravelMinutes(event.target.value)}
              />
            </div>
            {travelImpact.length > 0 && (
              <div role="alert" className="rounded-lg border border-destructive/40 bg-destructive/5 p-4 text-sm">
                <p className="font-semibold">El cambio afectaría estas citas. El margen anterior se conserva hasta resolverlas:</p>
                <ul className="mt-2 list-disc space-y-1 pl-5">
                  {travelImpact.map((pair, index) => (
                    <li key={index}>
                      Cita #{String(pair.earlier_appointment_id)} · {String(pair.earlier_business)} · {String(pair.earlier_start_at)}
                      {' → '}cita #{String(pair.later_appointment_id)} · {String(pair.later_business)} · {String(pair.later_start_at)}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <div className="flex justify-end">
              <Button type="submit" isLoading={isSavingTravel}>Guardar traslado</Button>
            </div>
          </form>
        </CardContent>
      </Card>

    </div>
  )
}
