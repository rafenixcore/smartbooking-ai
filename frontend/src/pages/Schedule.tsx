import { useEffect, useMemo, useState } from 'react';
import { CalendarDays, Clock, Save, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, EmptyState, Input } from '@/components/ui';
import { scheduleAPI } from '@/services/api';
import { useBusinessStore } from '@/store/businessStore';
import { localDateTimeToUtcIso } from '@/utils/businessTime';
import {
  ScheduleException,
  ScheduleExceptionFormData,
  ScheduleFormData,
  ScheduleRule,
} from '@/types';

const DAYS_OF_WEEK = [
  { value: 0, label: 'Domingo', shortLabel: 'Dom' },
  { value: 1, label: 'Lunes', shortLabel: 'Lun' },
  { value: 2, label: 'Martes', shortLabel: 'Mar' },
  { value: 3, label: 'Miércoles', shortLabel: 'Mié' },
  { value: 4, label: 'Jueves', shortLabel: 'Jue' },
  { value: 5, label: 'Viernes', shortLabel: 'Vie' },
  { value: 6, label: 'Sábado', shortLabel: 'Sáb' },
];

interface DaySchedule {
  day_of_week: number;
  is_configured: boolean;
  is_available: boolean;
  start_time: string;
  end_time: string;
}

interface ScheduleConflictReview {
  dayIndex: number;
  message: string;
  overlappingBusinessHours: Array<Record<string, unknown>>;
  affectedAppointments: Array<Record<string, unknown>>;
}

const DEFAULT_EXCEPTION_FORM: ScheduleExceptionFormData = {
  date: '',
  type: 'block',
  all_day: true,
  start_time: '09:00',
  end_time: '18:00',
  reason: '',
};

export function Schedule() {
  const { currentBusiness } = useBusinessStore();
  const [schedules, setSchedules] = useState<DaySchedule[]>([]);
  const [exceptions, setExceptions] = useState<ScheduleException[]>([]);
  const [exceptionForm, setExceptionForm] = useState<ScheduleExceptionFormData>(
    DEFAULT_EXCEPTION_FORM
  );
  const [showArchived, setShowArchived] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [isSaving, setIsSaving] = useState<number | null>(null);
  const [isSavingException, setIsSavingException] = useState(false);
  const [scheduleReview, setScheduleReview] = useState<ScheduleConflictReview | null>(null);
  const [exceptionReview, setExceptionReview] = useState<Array<{
    appointment_id: number
    start_at: string
    service_name: string
    interval_verified: boolean
  }> | null>(null);
  const [exceptionDecisions, setExceptionDecisions] = useState<Record<number, {
    action: '' | 'keep' | 'cancel' | 'reschedule'
    new_start: string
    manual_contact_confirmed: boolean
  }>>({});
  const [exceptionActionId, setExceptionActionId] = useState<number | null>(null);

  useEffect(() => {
    if (currentBusiness) {
      void loadSchedules();
      void loadExceptions();
    }
  }, [currentBusiness]);

  const visibleExceptions = useMemo(
    () => (showArchived ? exceptions : exceptions.filter((item) => !item.deleted_at)),
    [exceptions, showArchived]
  );

  const loadSchedules = async () => {
    if (!currentBusiness) return;
    setIsLoading(true);
    try {
      const data = await scheduleAPI.list(currentBusiness.id);

      const scheduleMap = new Map<number, ScheduleRule>();
      data.forEach((rule: ScheduleRule) => {
        scheduleMap.set(rule.day_of_week, rule);
      });

      const allDays = DAYS_OF_WEEK.map((day) => {
        const existing = scheduleMap.get(day.value);
        return {
          day_of_week: day.value,
          is_configured: Boolean(existing),
          is_available: existing?.is_available ?? false,
          start_time: existing?.start_time ?? '',
          end_time: existing?.end_time ?? '',
        };
      });

      setSchedules(allDays);
    } catch (error) {
      console.error('Error loading schedules:', error);
      toast.error('No se pudieron cargar los horarios');
    } finally {
      setIsLoading(false);
    }
  };

  const loadExceptions = async () => {
    if (!currentBusiness) return;
    try {
      const data = await scheduleAPI.listExceptions(currentBusiness.id, {
        includeDeleted: true,
      });
      setExceptions(
        [...data].sort((a, b) => {
          const byDate = a.date.localeCompare(b.date);
          if (byDate !== 0) return byDate;
          if (a.all_day !== b.all_day) return a.all_day ? -1 : 1;
          return (a.start_time || '').localeCompare(b.start_time || '');
        })
      );
    } catch (error) {
      console.error('Error loading schedule exceptions:', error);
      toast.error('No se pudieron cargar las excepciones');
    }
  };

  const handleToggleDay = (dayIndex: number) => {
    setScheduleReview(null);
    setSchedules((prev) =>
      prev.map((schedule, idx) =>
        idx === dayIndex
          ? { ...schedule, is_available: !schedule.is_available }
          : schedule
      )
    );
  };

  const handleTimeChange = (
    dayIndex: number,
    field: 'start_time' | 'end_time',
    value: string
  ) => {
    setScheduleReview(null);
    setSchedules((prev) =>
      prev.map((schedule, idx) =>
        idx === dayIndex ? { ...schedule, [field]: value } : schedule
      )
    );
  };

  const handleSaveDay = async (dayIndex: number, confirmConflicts = false) => {
    const schedule = schedules[dayIndex];
    setIsSaving(dayIndex);

    try {
      if (!currentBusiness) return;
      if (schedule.is_available && (!schedule.start_time || !schedule.end_time)) {
        toast.error('Indica la hora de apertura y cierre antes de guardar');
        return;
      }
      if (schedule.is_available && schedule.start_time >= schedule.end_time) {
        toast.error('La hora de inicio debe ser anterior a la hora de cierre');
        return;
      }
      const formData: ScheduleFormData = {
        day_of_week: schedule.day_of_week,
        is_available: schedule.is_available,
        start_time: schedule.start_time || '00:00',
        end_time: schedule.end_time || '00:00',
      };

      await scheduleAPI.create({ ...formData, business: currentBusiness.id }, confirmConflicts);
      await loadSchedules();
      setScheduleReview(null);
      toast.success(`Horario de ${DAYS_OF_WEEK[dayIndex].label} guardado correctamente`);
    } catch (error) {
      const detail = (error as any)?.response?.data?.detail;
      if (detail?.reason === 'schedule_conflicts') {
        setScheduleReview({
          dayIndex,
          message: detail.message || 'Revisa los horarios y citas antes de guardar.',
          overlappingBusinessHours: Array.isArray(detail.overlapping_business_hours)
            ? detail.overlapping_business_hours : [],
          affectedAppointments: Array.isArray(detail.affected_appointments)
            ? detail.affected_appointments : [],
        });
        return;
      }
      console.error('Error saving schedule:', error);
      toast.error('Error al guardar el horario');
    } finally {
      setIsSaving(null);
    }
  };

  const handleExceptionFieldChange = (
    field: keyof ScheduleExceptionFormData,
    value: string | boolean
  ) => {
    setExceptionForm((prev) => ({ ...prev, [field]: value }));
  };

  const handleSaveException = async () => {
    if (!currentBusiness) return;
    if (!exceptionForm.date) {
      toast.error('Selecciona una fecha para la excepción');
      return;
    }

    setIsSavingException(true);
    try {
      await scheduleAPI.createException({
        business: currentBusiness.id,
        date: exceptionForm.date,
        type: exceptionForm.type,
        all_day: exceptionForm.all_day,
        start_time: exceptionForm.all_day ? undefined : exceptionForm.start_time,
        end_time: exceptionForm.all_day ? undefined : exceptionForm.end_time,
        reason: exceptionForm.reason?.trim() || undefined,
      });

      await loadExceptions();
      setExceptionReview(null);
      setExceptionDecisions({});
      setExceptionForm(DEFAULT_EXCEPTION_FORM);
      toast.success('Excepción guardada correctamente');
    } catch (error: any) {
      console.error('Error creating schedule exception:', error);
      const detail = error?.response?.data?.detail;
      if (error?.response?.status === 409 && detail?.code === 'closure_appointment_decisions_required') {
        const affected = Array.isArray(detail.affected_appointments) ? detail.affected_appointments : [];
        setExceptionReview(affected);
        setExceptionDecisions(Object.fromEntries(affected.map((item: any) => [item.appointment_id, {
          action: '', new_start: '', manual_contact_confirmed: false,
        }])));
        return;
      }
      toast.error(typeof detail === 'string' ? detail : 'Error al guardar la excepción');
    } finally {
      setIsSavingException(false);
    }
  };

  const handleConfirmExceptionDecisions = async () => {
    if (!currentBusiness || !exceptionReview) return;
    const rows = exceptionReview.map((appointment) => ({
      ...appointment,
      decision: exceptionDecisions[appointment.appointment_id],
    }));
    if (rows.some(({ decision }) => !decision?.action)) {
      toast.error('Elige una acción para cada cita afectada');
      return;
    }
    if (rows.some(({ decision }) =>
      (decision.action === 'cancel' || decision.action === 'reschedule') && !decision.manual_contact_confirmed
    )) {
      toast.error('Confirma el contacto manual antes de cancelar o reprogramar una cita');
      return;
    }
    if (rows.some(({ decision }) => decision.action === 'reschedule' && !decision.new_start)) {
      toast.error('Elige una nueva fecha y hora para cada cita que reprogramas');
      return;
    }

    setIsSavingException(true);
    try {
      await scheduleAPI.createException({
        business: currentBusiness.id,
        date: exceptionForm.date,
        type: exceptionForm.type,
        all_day: exceptionForm.all_day,
        start_time: exceptionForm.all_day ? undefined : exceptionForm.start_time,
        end_time: exceptionForm.all_day ? undefined : exceptionForm.end_time,
        reason: exceptionForm.reason?.trim() || undefined,
        confirm_conflicts: true,
        appointment_decisions: rows.map(({ appointment_id, decision }) => ({
          appointment_id,
          action: decision.action as 'keep' | 'cancel' | 'reschedule',
          ...(decision.action === 'reschedule' ? {
            new_start: localDateTimeToUtcIso(decision.new_start, currentBusiness.timezone || 'America/Santo_Domingo'),
          } : {}),
          manual_contact_confirmed: decision.manual_contact_confirmed,
        })),
      });
      await loadExceptions();
      setExceptionForm(DEFAULT_EXCEPTION_FORM);
      setExceptionReview(null);
      setExceptionDecisions({});
      toast.success('Cierre aplicado y decisión de cada cita guardada. El contacto a clientes fue manual.');
    } catch (error: any) {
      console.error('Error applying closure decisions:', error);
      const detail = error?.response?.data?.detail;
      if (error?.response?.status === 409 && detail?.code === 'closure_appointment_decisions_required') {
        const affected = Array.isArray(detail.affected_appointments) ? detail.affected_appointments : [];
        setExceptionReview(affected);
        setExceptionDecisions((prev) => Object.fromEntries(affected.map((item: any) => [
          item.appointment_id,
          prev[item.appointment_id] || { action: '', new_start: '', manual_contact_confirmed: false },
        ])));
      } else {
        toast.error(typeof detail === 'string' ? detail : 'No se pudo aplicar el cierre y sus decisiones');
      }
    } finally {
      setIsSavingException(false);
    }
  };

  const handleArchiveException = async (exceptionId: number) => {
    setExceptionActionId(exceptionId);
    try {
      await scheduleAPI.archiveException(exceptionId);
      await loadExceptions();
      toast.success('Excepción archivada');
    } catch (error: any) {
      console.error('Error archiving schedule exception:', error);
      toast.error(error?.response?.data?.detail || 'No se pudo archivar la excepción');
    } finally {
      setExceptionActionId(null);
    }
  };

  // Restore de excepciones eliminado post-MVP (fase 1): el endpoint ya no existe,
  // el soft-delete de la columna se queda. Las archivadas quedan visibles sin acción.

  const formatExceptionDate = (value: string) =>
    new Date(value + 'T00:00:00').toLocaleDateString('es-DO', {
      weekday: 'long',
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    });

  const formatExceptionRange = (item: ScheduleException) => {
    if (item.all_day) return 'Día completo';
    return `${item.start_time || '--:--'} - ${item.end_time || '--:--'}`;
  };

  if (isLoading) {
    return (
      <div className="p-6 flex items-center justify-center">
        <div className="text-muted-foreground">Cargando horarios...</div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-foreground">Configuración de Horarios</h1>
        <p className="text-muted-foreground mt-2">
          Define tu horario semanal y bloquea o abre días específicos desde calendario
        </p>
      </div>

      {new URLSearchParams(window.location.search).get('setup') === 'required' && (
        <div role="status" className="rounded-lg border border-primary/30 bg-primary/5 p-4 text-sm">
          El perfil está guardado. Configura y guarda cada día de atención antes de ofrecer citas.
          Los días sin configurar no tendrán horarios disponibles.
        </div>
      )}

      <div className="grid gap-4">
        {schedules.map((schedule, index) => {
          const dayInfo = DAYS_OF_WEEK[index];

          return (
            <Card key={dayInfo.value}>
              <CardContent className="p-6">
                <div className="flex flex-col md:flex-row md:items-center gap-4 md:gap-6">
                  <div className="w-full md:w-32">
                    <div className="flex items-center gap-3">
                      <input
                        type="checkbox"
                        id={`day-${dayInfo.value}`}
                        checked={schedule.is_available}
                        onChange={() => handleToggleDay(index)}
                        className="h-5 w-5 rounded border-gray-300"
                      />
                      <label
                        htmlFor={`day-${dayInfo.value}`}
                        className="text-base font-medium text-foreground cursor-pointer"
                      >
                        {dayInfo.label}
                      </label>
                      {!schedule.is_configured && (
                        <Badge variant="default" className="bg-amber-100 text-amber-900">Sin configurar</Badge>
                      )}
                    </div>
                  </div>

                  {schedule.is_available ? (
                    <div className="flex flex-col sm:flex-row sm:items-center gap-4 flex-1">
                      <div className="flex items-center gap-3 flex-1">
                        <Clock className="h-4 w-4 text-muted-foreground hidden sm:block" />
                        <div className="flex flex-wrap items-center gap-2">
                          <Input
                            type="time"
                            value={schedule.start_time}
                            onChange={(e) =>
                              handleTimeChange(index, 'start_time', e.target.value)
                            }
                            className="w-full sm:w-32"
                          />
                          <span className="hidden sm:inline text-muted-foreground">a</span>
                          <Input
                            type="time"
                            value={schedule.end_time}
                            onChange={(e) => handleTimeChange(index, 'end_time', e.target.value)}
                            className="w-full sm:w-32"
                          />
                        </div>
                      </div>

                      <Button
                        onClick={() => handleSaveDay(index)}
                        isLoading={isSaving === index}
                        size="sm"
                        className="w-full sm:w-auto"
                      >
                        <Save className="h-4 w-4 mr-2" />
                        Guardar
                      </Button>
                    </div>
                  ) : (
                    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 flex-1">
                      {schedule.is_configured ? (
                        <Badge variant="default" className="w-fit bg-muted text-muted-foreground">
                          Cerrado
                        </Badge>
                      ) : (
                        <span className="text-sm text-muted-foreground">Activa el día y define sus horas para configurarlo.</span>
                      )}
                      <Button
                        onClick={() => handleSaveDay(index)}
                        isLoading={isSaving === index}
                        size="sm"
                        className="w-full sm:w-auto"
                      >
                        <Save className="h-4 w-4 mr-2" />
                        Guardar
                      </Button>
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {scheduleReview && (
        <Card className="border-amber-500/50">
          <CardHeader>
            <CardTitle>Revisa el impacto del horario</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-muted-foreground">{scheduleReview.message}</p>
            <p className="text-sm font-medium">
              {currentBusiness?.name} · {DAYS_OF_WEEK[scheduleReview.dayIndex]?.label}
              {' '}{schedules[scheduleReview.dayIndex]?.is_available
                ? `${schedules[scheduleReview.dayIndex]?.start_time}–${schedules[scheduleReview.dayIndex]?.end_time}`
                : 'Cerrado'}
            </p>
            {scheduleReview.overlappingBusinessHours.length > 0 && (
              <section>
                <h3 className="text-sm font-semibold">Coincide con el horario de otro negocio</h3>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
                  {scheduleReview.overlappingBusinessHours.map((item, index) => (
                    <li key={`${String(item.business_id)}-${index}`}>
                      {String(item.business_name)} · {DAYS_OF_WEEK[Number(item.day_of_week)]?.label || 'Día'}
                      {' '}{String(item.start_time)}–{String(item.end_time)} · {String(item.date)}
                      {item.timezone ? ` (${String(item.timezone)})` : ''}
                    </li>
                  ))}
                </ul>
              </section>
            )}
            {scheduleReview.affectedAppointments.length > 0 && (
              <section>
                <h3 className="text-sm font-semibold">Citas futuras que quedarían fuera del horario</h3>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
                  {scheduleReview.affectedAppointments.map((item, index) => (
                    <li key={`${String(item.appointment_id)}-${index}`}>
                      Cita #{String(item.appointment_id)} · {String(item.start_at)}
                    </li>
                  ))}
                </ul>
              </section>
            )}
            <p className="text-xs text-muted-foreground">
              Confirmar guarda el horario indicado. No mueve ni cancela citas y la disponibilidad seguirá rechazando solapamientos reales.
            </p>
            <div className="flex flex-wrap justify-end gap-2">
              <Button variant="secondary" onClick={() => setScheduleReview(null)}>
                Corregir horario
              </Button>
              <Button onClick={() => void handleSaveDay(scheduleReview.dayIndex, true)}>
                Confirmar y guardar horario
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
          <CardTitle className="flex items-center gap-2">
            <CalendarDays className="h-5 w-5 text-primary" />
            Excepciones por Fecha
          </CardTitle>
          <Button
            variant={showArchived ? 'secondary' : 'outline'}
            size="sm"
            onClick={() => setShowArchived((prev) => !prev)}
          >
            {showArchived ? 'Ocultar archivadas' : 'Mostrar archivadas'}
          </Button>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-6 gap-3">
            <Input
              label="Fecha"
              type="date"
              value={exceptionForm.date}
              onChange={(e) => handleExceptionFieldChange('date', e.target.value)}
            />

            <div className="w-full">
              <label className="block text-sm font-semibold text-foreground mb-2">Tipo</label>
              <select
                value={exceptionForm.type}
                onChange={(e) =>
                  handleExceptionFieldChange(
                    'type',
                    e.target.value as ScheduleExceptionFormData['type']
                  )
                }
                className="flex h-11 w-full rounded-lg border-2 border-input bg-background px-4 py-2 text-sm transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/20 focus-visible:border-primary hover:border-primary/40"
              >
                <option value="block">Bloquear</option>
                <option value="open">Abrir excepcionalmente</option>
              </select>
            </div>

            <div className="w-full md:col-span-2 flex items-end">
              <label className="inline-flex items-center gap-2 text-sm font-medium text-foreground">
                <input
                  type="checkbox"
                  checked={exceptionForm.all_day}
                  onChange={(e) => handleExceptionFieldChange('all_day', e.target.checked)}
                  className="h-4 w-4 rounded border-gray-300"
                />
                Día completo
              </label>
            </div>

            {!exceptionForm.all_day && (
              <>
                <Input
                  label="Desde"
                  type="time"
                  value={exceptionForm.start_time}
                  onChange={(e) => handleExceptionFieldChange('start_time', e.target.value)}
                />
                <Input
                  label="Hasta"
                  type="time"
                  value={exceptionForm.end_time}
                  onChange={(e) => handleExceptionFieldChange('end_time', e.target.value)}
                />
              </>
            )}
          </div>

          <Input
            label="Motivo (opcional)"
            value={exceptionForm.reason || ''}
            onChange={(e) => handleExceptionFieldChange('reason', e.target.value)}
            placeholder="Ej: feriado, mantenimiento, evento privado"
          />

          {exceptionReview && (
            <div className="rounded-lg border border-amber-500/40 bg-amber-500/5 p-4 space-y-4">
              <div>
                <h3 className="font-semibold">Citas afectadas por este cierre</h3>
                <p className="text-sm text-muted-foreground">
                  Decide una acción para cada cita. Si la hora operativa de una cita heredada no está comprobada,
                  el día completo cuenta como afectado.
                </p>
              </div>
              {exceptionReview.map((appointment) => {
                const decision = exceptionDecisions[appointment.appointment_id];
                return (
                  <div key={appointment.appointment_id} className="rounded-md border border-border/60 bg-background p-3 space-y-3">
                    <div className="text-sm">
                      <strong>Cita #{appointment.appointment_id}</strong> · {appointment.service_name} · {appointment.start_at}
                      {!appointment.interval_verified && <span className="ml-2 text-amber-700">intervalo no comprobado</span>}
                    </div>
                    <div>
                      <label htmlFor={`closure-decision-${appointment.appointment_id}`} className="block text-sm font-medium mb-1">Decisión del dueño</label>
                      <select
                        id={`closure-decision-${appointment.appointment_id}`}
                        className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                        value={decision?.action || ''}
                        onChange={(e) => setExceptionDecisions((prev) => ({
                          ...prev,
                          [appointment.appointment_id]: {
                            ...(prev[appointment.appointment_id] || { new_start: '', manual_contact_confirmed: false }),
                            action: e.target.value as '' | 'keep' | 'cancel' | 'reschedule',
                          },
                        }))}
                      >
                        <option value="">Seleccionar…</option>
                        <option value="keep">Aplicar cierre y conservar esta cita</option>
                        <option value="reschedule">Reprogramar la cita</option>
                        <option value="cancel">Cancelar la cita</option>
                      </select>
                    </div>
                    {decision?.action === 'reschedule' && (
                      <Input
                        label="Nueva fecha y hora"
                        type="datetime-local"
                        value={decision.new_start}
                        onChange={(e) => setExceptionDecisions((prev) => ({
                          ...prev,
                          [appointment.appointment_id]: { ...decision, new_start: e.target.value },
                        }))}
                        required
                      />
                    )}
                    {(decision?.action === 'cancel' || decision?.action === 'reschedule') && (
                      <label className="flex items-start gap-2 text-sm text-muted-foreground">
                        <input
                          type="checkbox"
                          checked={decision.manual_contact_confirmed}
                          onChange={(e) => setExceptionDecisions((prev) => ({
                            ...prev,
                            [appointment.appointment_id]: { ...decision, manual_contact_confirmed: e.target.checked },
                          }))}
                          className="mt-1"
                        />
                        Confirmo que contacté manualmente al cliente para acordar este cambio.
                      </label>
                    )}
                  </div>
                );
              })}
              <div className="flex justify-end gap-2">
                <Button variant="outline" onClick={() => { setExceptionReview(null); setExceptionDecisions({}); }}>
                  Volver
                </Button>
                <Button onClick={() => void handleConfirmExceptionDecisions()} isLoading={isSavingException}>
                  Aplicar cierre y decisiones
                </Button>
              </div>
            </div>
          )}

          {!exceptionReview && <div className="flex justify-end">
            <Button onClick={handleSaveException} isLoading={isSavingException}>
              <Save className="h-4 w-4 mr-2" />
              Guardar excepción
            </Button>
          </div>}

          <div className="space-y-3">
            {visibleExceptions.length === 0 ? (
              <EmptyState
                icon={<CalendarDays className="h-6 w-6" />}
                title="Sin excepciones por ahora"
                description="Agrega cierres por feriados, vacaciones o aperturas especiales cuando lo necesites."
              />
            ) : (
              visibleExceptions.map((item) => (
                <div
                  key={item.id}
                  className="rounded-lg border border-border/60 p-4 flex flex-col md:flex-row md:items-center md:justify-between gap-3"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <Badge variant={item.type === 'block' ? 'destructive' : 'success'}>
                        {item.type === 'block' ? 'Bloqueo' : 'Apertura'}
                      </Badge>
                      {item.deleted_at ? <Badge variant="outline">Archivada</Badge> : null}
                    </div>
                    <div className="text-sm font-semibold text-foreground">
                      {formatExceptionDate(item.date)}
                    </div>
                    <div className="text-sm text-muted-foreground">
                      {formatExceptionRange(item)}
                      {item.reason ? ` · ${item.reason}` : ''}
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    {!item.deleted_at && (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handleArchiveException(item.id)}
                        isLoading={exceptionActionId === item.id}
                      >
                        <Trash2 className="h-4 w-4 mr-1" />
                        Archivar
                      </Button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Información</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="space-y-2 text-sm text-muted-foreground">
            <li>• El horario semanal define tu disponibilidad base</li>
            <li>• Las excepciones por fecha tienen prioridad sobre el horario semanal</li>
            <li>• Usa “Bloquear” para cierres puntuales y “Abrir” para horarios especiales</li>
            <li>• Al archivar una excepción, se conserva el historial (soft delete)</li>
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
