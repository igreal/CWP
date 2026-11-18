export interface PasswordValidationResult {
  isValid: boolean;
  errors: string[];
}

const COMMON_PASSWORDS = new Set([
  'password', '123456', '123456789', '12345678', 'qwerty', 'abc123', 'admin', 'password1',
]);

export function validatePassword(password: string): PasswordValidationResult {
  const errors: string[] = [];
  if (password.length < 8) errors.push('Mínimo 8 caracteres');
  if (!/[A-Z]/.test(password)) errors.push('Al menos una mayúscula');
  if (!/[a-z]/.test(password)) errors.push('Al menos una minúscula');
  if (!/\d/.test(password)) errors.push('Al menos un número');
  if (!/[^A-Za-z0-9]/.test(password)) errors.push('Al menos un carácter especial');
  if (COMMON_PASSWORDS.has(password.toLowerCase())) errors.push('Contraseña demasiado común');
  return { isValid: errors.length === 0, errors };
}
