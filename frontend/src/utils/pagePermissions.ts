import type { User, MyAccess } from '../types';

export function isPlatformAdmin(user: User | null, access: MyAccess | null): boolean {
  return Boolean(user?.is_superadmin || user?.is_platform_admin || access?.permisos.admin);
}

export function canEditPage(
  pageId: string,
  user: User | null,
  access: MyAccess | null,
): boolean {
  if (!user && !access) return false;
  if (isPlatformAdmin(user, access)) return true;
  const perm = `EDIT_PAGE_${pageId.replace(/-/g, '_').toUpperCase()}`;
  return Boolean(access?.permission_names?.includes(perm));
}

export function slugifyCatalog(value: string): string {
  return value
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 80);
}

export function linesToList(text: string): string[] {
  return text
    .split('\n')
    .map((s) => s.trim())
    .filter(Boolean);
}

export function listToLines(items: unknown[] | undefined): string {
  return (items ?? []).map(String).join('\n');
}

export function formatCatalogSlug(slug: string): string {
  return slug.replace(/_/g, ' ');
}
