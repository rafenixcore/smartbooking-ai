import { useState, useEffect } from 'react';
import { Plus, Edit2, Search, Phone, Mail, Users } from 'lucide-react';
import { toast } from 'sonner';
import { customersAPI } from '@/services/api';
import { useBusinessStore } from '@/store/businessStore';
import { Customer, CustomerFormData } from '@/types';
import { formatPhone } from '@/utils/formatters';
import { normalizeCustomerPhone } from '@/utils/channelPhone';
import { Button, Input, Modal, Card, CardContent, Table, TableHeader, TableBody, TableRow, TableHead, TableCell, Badge, Skeleton, ConfirmationModal, EmptyState } from '@/components/ui';

type DuplicateCandidate = { id: number; name?: string | null; phone_number: string };

export function Customers() {
  const { currentBusiness } = useBusinessStore();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [filteredCustomers, setFilteredCustomers] = useState<Customer[]>([]);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isConfirmModalOpen, setIsConfirmModalOpen] = useState(false);
  const [customerToDelete, setCustomerToDelete] = useState<number | null>(null);
  const [editingCustomer, setEditingCustomer] = useState<Customer | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [customerTotal, setCustomerTotal] = useState(0)
  const [customerOffset, setCustomerOffset] = useState(0)
  const [duplicateCandidates, setDuplicateCandidates] = useState<DuplicateCandidate[]>([]);
  const [mergePrimaryId, setMergePrimaryId] = useState<number | null>(null);
  const [mergePrimaryName, setMergePrimaryName] = useState('');
  const [suggestedMergeName, setSuggestedMergeName] = useState('');
  const [formData, setFormData] = useState<CustomerFormData>({
    name: '',
    phone: '',
    email: '',
    is_active: true,
  });

  const duplicateGroups = (() => {
    const groups = new Map<string, Customer[]>();
    customers.filter((customer) => customer.is_active).forEach((customer) => {
      const key = normalizeCustomerPhone(customer.phone);
      if (!key) return;
      groups.set(key, [...(groups.get(key) || []), customer]);
    });
    return [...groups.values()].filter((group) => group.length > 1);
  })();

  useEffect(() => {
    if (!currentBusiness) return
    const timeout = window.setTimeout(() => { void loadCustomers(0, searchQuery) }, 250)
    return () => window.clearTimeout(timeout)
  }, [currentBusiness?.id, searchQuery])

  async function loadCustomers(offset = customerOffset, query = searchQuery) {
    if (!currentBusiness) return;
    try {
      setIsLoading(true)
      const data = await customersAPI.list(currentBusiness.id, offset, 50, query.trim() || undefined)
      setCustomers(data.results || data);
      setFilteredCustomers(data.results || data);
      setCustomerTotal(data.count ?? data.results?.length ?? 0)
      setCustomerOffset(data.offset ?? offset)
    } catch (error) {
      console.error('Error loading customers:', error);
    } finally {
      setIsLoading(false)
    }
  }

  const handleOpenModal = (customer?: Customer) => {
    if (customer) {
      setEditingCustomer(customer);
      setFormData({
        name: customer.name,
        phone: customer.phone,
        email: customer.email || '',
        is_active: customer.is_active,
      });
    } else {
      setEditingCustomer(null);
      setFormData({
        name: '',
        phone: '',
        email: '',
        is_active: true,
      });
    }
    setIsModalOpen(true);
  };

  const handleCloseModal = () => {
    setIsModalOpen(false);
    setEditingCustomer(null);
  };

  const handleReviewDuplicates = (candidates: DuplicateCandidate[], suggestedName = '') => {
    setIsModalOpen(false);
    setDuplicateCandidates(candidates);
    setMergePrimaryId(null);
    setMergePrimaryName(suggestedName);
    setSuggestedMergeName(suggestedName);
  };

  const handleMergeCustomers = async () => {
    if (!currentBusiness || mergePrimaryId === null) return;
    setIsLoading(true);
    try {
      const duplicateIds = duplicateCandidates
        .map((customer) => customer.id)
        .filter((id) => id !== mergePrimaryId);
      const result = await customersAPI.merge(currentBusiness.id, {
        primary_customer_id: mergePrimaryId,
        duplicate_customer_ids: duplicateIds,
        primary_name: mergePrimaryName,
      });
      setDuplicateCandidates([]);
      setMergePrimaryId(null);
      setMergePrimaryName('');
      setSuggestedMergeName('');
      await loadCustomers();
      toast.success(
        `Ficha resuelta; ${result.appointments_moved} citas y ${result.waitlist_entries_moved} entradas conservadas`
      );
    } catch (error) {
      const detail = (error as any)?.response?.data?.detail;
      const candidates = detail?.candidates;
      if (Array.isArray(candidates)) {
        setDuplicateCandidates(candidates);
        setMergePrimaryId(null);
        toast.error('Las fichas cambiaron. Revisa el grupo actualizado antes de unirlo.');
      } else {
        toast.error('No se pudieron unir las fichas; no se cambió ninguna cita');
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);

    try {
      if (!formData.name.trim()) {
        toast.error('El nombre del cliente es obligatorio');
        return;
      }
      if (!formData.phone.trim()) {
        toast.error('El teléfono del cliente es obligatorio');
        return;
      }

      if (editingCustomer) {
        if (!currentBusiness) return;
        await customersAPI.update(editingCustomer.id, formData, currentBusiness.id);
      } else {
        if (!currentBusiness) return;
        await customersAPI.create({ ...formData, business: currentBusiness.id });
      }
      await loadCustomers();
      toast.success(editingCustomer ? 'Cliente actualizado correctamente' : 'Cliente creado correctamente');
      handleCloseModal();
    } catch (error) {
      console.error('Error saving customer:', error);
      const detail = (error as any)?.response?.data?.detail;
      if (detail?.reason === 'duplicate_customer_phone' && Array.isArray(detail.candidates)) {
        handleReviewDuplicates(detail.candidates, formData.name.trim());
        toast.error('Ya hay fichas con ese teléfono. Revísalas antes de continuar.');
      } else {
        toast.error('Error al guardar el cliente');
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleDeleteClick = (id: number) => {
    setCustomerToDelete(id);
    setIsConfirmModalOpen(true);
  };

  const handleConfirmDelete = async () => {
    if (!customerToDelete || !currentBusiness) return;
    setIsLoading(true);
    try {
      await customersAPI.delete(customerToDelete, currentBusiness.id);
      await loadCustomers();
      toast.success('Cliente archivado; sus citas se conservaron');
      setIsConfirmModalOpen(false);
    } catch (error) {
      console.error('Error deleting customer:', error);
      toast.error('Error al archivar el cliente');
    } finally {
      setIsLoading(false);
      setCustomerToDelete(null);
    }
  };

  const handleRestore = async (customer: Customer) => {
    if (!currentBusiness) return;
    try {
      await customersAPI.update(customer.id, { is_active: true }, currentBusiness.id);
      await loadCustomers();
      toast.success('Cliente restaurado');
    } catch (error) {
      console.error('Error restoring customer:', error);
      toast.error('Error al restaurar el cliente');
    }
  };

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold text-foreground">Clientes</h1>
        <Button onClick={() => handleOpenModal()}>
          <Plus className="mr-2 h-4 w-4" />
          Nuevo Cliente
        </Button>
      </div>

      {/* Search Bar */}
      <Card>
        <CardContent className="pt-6">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Buscar por nombre, teléfono o email..."
              value={searchQuery}
              onChange={(e: React.ChangeEvent<HTMLInputElement>) => setSearchQuery(e.target.value)}
              className="pl-10"
            />
          </div>
        </CardContent>
      </Card>

      {duplicateGroups.length > 0 && (
        <Card>
          <CardContent className="p-4 space-y-3">
            <div>
              <h2 className="font-semibold text-foreground">Fichas con teléfonos duplicados</h2>
              <p className="text-sm text-muted-foreground">Elige qué ficha conservar. Las citas y entradas de lista de espera se trasladan a esa ficha; las demás quedan archivadas.</p>
            </div>
            {duplicateGroups.map((group) => (
              <div key={normalizeCustomerPhone(group[0].phone)} className="flex flex-wrap items-center justify-between gap-3 rounded-md border p-3">
                <div className="text-sm">
                  <strong>{formatPhone(group[0].phone)}</strong>
                  <span className="ml-2 text-muted-foreground">{group.map((item) => item.name).join(' · ')}</span>
                </div>
                <Button size="sm" variant="outline" onClick={() => handleReviewDuplicates(
                  group.map((item) => ({ id: item.id, name: item.name, phone_number: item.phone })))
                }>
                  Revisar y unir
                </Button>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Customers Table / Cards */}
      <div>
        {/* Table View - Hidden on mobile */}
        <div className="hidden md:block">
          <Card>
            <CardContent className="pt-6">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Nombre</TableHead>
                    <TableHead>Teléfono</TableHead>
                    <TableHead>Email</TableHead>
                    <TableHead>Registrado</TableHead>
                    <TableHead>Estado</TableHead>
                    <TableHead className="text-right">Acciones</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {isLoading ? (
                    [1, 2, 3, 4, 5].map((i) => (
                      <TableRow key={i}>
                        <TableCell className="pl-6"><Skeleton className="h-10 w-32" /></TableCell>
                        <TableCell><Skeleton className="h-10 w-24" /></TableCell>
                        <TableCell><Skeleton className="h-10 w-40" /></TableCell>
                        <TableCell className="text-right pr-6"><Skeleton className="h-8 w-16 ml-auto" /></TableCell>
                      </TableRow>
                    ))
                  ) : filteredCustomers.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={6} className="text-center text-muted-foreground py-8">
                        {searchQuery ? (
                          'No se encontraron clientes'
                        ) : (
                          <EmptyState
                            icon={<Users className="h-6 w-6" />}
                            title="Aún no tienes clientes"
                            description="Puedes crearlos manualmente o dejar que aparezcan cuando un cliente escriba por WhatsApp."
                            actionLabel="Nuevo cliente"
                            onAction={() => handleOpenModal()}
                          />
                        )}
                      </TableCell>
                    </TableRow>
                  ) : (
                    filteredCustomers.map((customer) => (
                      <TableRow key={customer.id}>
                        <TableCell className="font-medium">{customer.name}</TableCell>
                        <TableCell>
                          <div className="flex items-center gap-2">
                            <Phone className="h-4 w-4 text-muted-foreground" />
                            {formatPhone(customer.phone)}
                          </div>
                        </TableCell>
                        <TableCell>
                          {customer.email ? (
                            <div className="flex items-center gap-2">
                              <Mail className="h-4 w-4 text-muted-foreground" />
                              {customer.email}
                            </div>
                          ) : (
                            <span className="text-muted-foreground">-</span>
                          )}
                        </TableCell>
                        <TableCell className="text-muted-foreground">
                          {new Date(customer.created_at).toLocaleDateString('es-DO')}
                        </TableCell>
                        <TableCell>
                          <Badge variant={customer.is_active ? 'success' : 'default'}>
                            {customer.is_active ? 'Activo' : 'Archivado'}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-right">
                          <div className="flex justify-end gap-2">
                            <Button
                              size="sm"
                              variant="ghost"
                              aria-label="Editar cliente"
                              onClick={() => handleOpenModal(customer)}
                            >
                              <Edit2 className="h-4 w-4" />
                            </Button>
                            {customer.is_active ? (
                              <Button size="sm" variant="outline" onClick={() => handleDeleteClick(customer.id)}>
                                Archivar
                              </Button>
                            ) : (
                              <Button size="sm" variant="outline" onClick={() => void handleRestore(customer)}>
                                Restaurar
                              </Button>
                            )}
                          </div>
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>

        {/* Card View - Visible only on mobile */}
        <div className="grid grid-cols-1 gap-4 md:hidden">
          {isLoading ? (
            [1, 2, 3].map((i) => (
              <Card key={i} className="h-40">
                <CardContent className="p-4 space-y-4">
                  <div className="flex justify-between items-start">
                    <div className="space-y-2">
                      <Skeleton className="h-6 w-32" />
                      <Skeleton className="h-4 w-24" />
                    </div>
                    <Skeleton className="h-8 w-8 rounded-full" />
                  </div>
                  <Skeleton className="h-10 w-full" />
                </CardContent>
              </Card>
            ))
          ) : filteredCustomers.length === 0 ? (
            <Card>
              <CardContent>
                {searchQuery ? (
                  <div className="py-8 text-center text-muted-foreground">No se encontraron clientes</div>
                ) : (
                  <EmptyState
                    icon={<Users className="h-6 w-6" />}
                    title="Aún no tienes clientes"
                    description="Registra un cliente manualmente para crear citas desde el panel."
                    actionLabel="Nuevo cliente"
                    onAction={() => handleOpenModal()}
                  />
                )}
              </CardContent>
            </Card>
          ) : (
            filteredCustomers.map((customer) => (
              <Card key={customer.id} className="overflow-hidden border-l-4 border-l-primary/50">
                <CardContent className="p-4 space-y-3">
                  <div className="flex justify-between items-start">
                    <div>
                      <div className="font-bold text-lg text-foreground">{customer.name}</div>
                      <div className="text-xs text-muted-foreground">Registrado: {new Date(customer.created_at).toLocaleDateString('es-DO')}</div>
                      <Badge className="mt-1" variant={customer.is_active ? 'success' : 'default'}>
                        {customer.is_active ? 'Activo' : 'Archivado'}
                      </Badge>
                    </div>
                    <div className="flex gap-1">
                      <Button
                        size="sm"
                        variant="ghost"
                        className="h-8 w-8 p-0"
                        onClick={() => handleOpenModal(customer)}
                      >
                        <Edit2 className="h-4 w-4" />
                      </Button>
                      {customer.is_active ? (
                        <Button size="sm" variant="outline" onClick={() => handleDeleteClick(customer.id)}>
                          Archivar
                        </Button>
                      ) : (
                        <Button size="sm" variant="outline" onClick={() => void handleRestore(customer)}>
                          Restaurar
                        </Button>
                      )}
                    </div>
                  </div>

                  <div className="space-y-2 pt-2 border-t border-border/40">
                    <div className="flex items-center gap-3 text-sm">
                      <div className="p-1.5 bg-primary/10 rounded-md">
                        <Phone className="h-3.5 w-3.5 text-primary" />
                      </div>
                      <span className="font-medium">{formatPhone(customer.phone)}</span>
                    </div>
                    {customer.email && (
                      <div className="flex items-center gap-3 text-sm text-muted-foreground">
                        <div className="p-1.5 bg-muted rounded-md">
                          <Mail className="h-3.5 w-3.5" />
                        </div>
                        <span className="truncate">{customer.email}</span>
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
        {customerTotal > 50 && (
          <div className="mt-4 flex items-center justify-between text-sm">
            <span>{customerOffset + 1}–{Math.min(customerOffset + customers.length, customerTotal)} de {customerTotal}</span>
            <div className="flex gap-2">
              <Button size="sm" variant="outline" disabled={customerOffset === 0 || isLoading} onClick={() => void loadCustomers(Math.max(0, customerOffset - 50))}>Anterior</Button>
              <Button size="sm" variant="outline" disabled={customerOffset + customers.length >= customerTotal || isLoading} onClick={() => void loadCustomers(customerOffset + 50)}>Siguiente</Button>
            </div>
          </div>
        )}
      </div>

      {/* Modal */}
      <Modal
        isOpen={isModalOpen}
        onClose={handleCloseModal}
        title={editingCustomer ? 'Editar Cliente' : 'Nuevo Cliente'}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <Input
            label="Nombre completo"
            value={formData.name}
            onChange={(e: React.ChangeEvent<HTMLInputElement>) => setFormData({ ...formData, name: e.target.value })}
            required
          />
          <Input
            label="Teléfono"
            type="tel"
            placeholder="+1 809 555 1234"
            value={formData.phone}
            onChange={(e: React.ChangeEvent<HTMLInputElement>) => setFormData({ ...formData, phone: e.target.value })}
            required
          />
          <Input
            label="Email (opcional)"
            type="email"
            value={formData.email}
            onChange={(e: React.ChangeEvent<HTMLInputElement>) => setFormData({ ...formData, email: e.target.value })}
          />
          <div className="flex justify-end gap-3 pt-4">
            <Button type="button" variant="outline" onClick={handleCloseModal}>
              Cancelar
            </Button>
            <Button type="submit" isLoading={isLoading}>
              {editingCustomer ? 'Actualizar' : 'Crear'}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={duplicateCandidates.length > 0}
        onClose={() => { setDuplicateCandidates([]); setMergePrimaryId(null); }}
        title="Revisar fichas duplicadas"
      >
        <div className="space-y-4">
          <p className="text-sm text-muted-foreground">
            Selecciona la ficha que conservará el nombre. Las demás se archivarán y sus citas/lista de espera pasarán a la ficha principal.
          </p>
          <fieldset className="space-y-2">
            <legend className="mb-2 text-sm font-medium">Ficha principal</legend>
            {duplicateCandidates.map((candidate) => (
              <label key={candidate.id} className="flex cursor-pointer items-start gap-3 rounded-md border p-3">
                <input
                  type="radio"
                  name="customer-merge-primary"
                  checked={mergePrimaryId === candidate.id}
                  onChange={() => {
                    setMergePrimaryId(candidate.id);
                    setMergePrimaryName(suggestedMergeName || candidate.name || '');
                  }}
                />
                <span><strong>{candidate.name || 'Sin nombre'}</strong><br /><span className="text-sm text-muted-foreground">{formatPhone(candidate.phone_number)}</span></span>
              </label>
            ))}
          </fieldset>
          {mergePrimaryId !== null && (
            <Input
              label="Nombre que conservará la ficha principal"
              value={mergePrimaryName}
              onChange={(event) => setMergePrimaryName(event.target.value)}
            />
          )}
          <div className="flex justify-end gap-3">
            <Button variant="outline" onClick={() => { setDuplicateCandidates([]); setMergePrimaryId(null); }}>Cancelar</Button>
            <Button onClick={() => void handleMergeCustomers()} isLoading={isLoading} disabled={mergePrimaryId === null}>
              {duplicateCandidates.length > 1 ? 'Confirmar unión' : 'Usar ficha'}
            </Button>
          </div>
        </div>
      </Modal>

      <ConfirmationModal
        isOpen={isConfirmModalOpen}
        onClose={() => setIsConfirmModalOpen(false)}
        onConfirm={handleConfirmDelete}
        title="Archivar Cliente"
        message="El cliente dejará de aparecer en el selector de nuevas citas. El historial y las citas existentes se conservarán; podrás restaurarlo después."
        confirmText="Archivar cliente"
        cancelText="Cancelar"
        isLoading={isLoading}
      />
    </div>
  );
}
