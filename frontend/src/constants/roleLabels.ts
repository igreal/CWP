export const ROLE_LABELS: Record<string, string> = {
  super_admin: 'Super Admin',
  admin: 'Administrador',
  operador: 'Operador',
  operador_npl: 'Operador',
  auditor: 'Auditor',
};

export function formatRoleLabel(name: string): string {
  return ROLE_LABELS[name] || name;
}
