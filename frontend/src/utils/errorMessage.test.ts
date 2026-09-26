import { describe, expect, it } from 'vitest';
import { errorMessage } from './errorMessage';

function axiosLike(detail: unknown) {
  return { response: { data: { detail } } };
}

describe('errorMessage', () => {
  it('devuelve un detail string tal cual', () => {
    expect(errorMessage(axiosLike('CSRF token ausente'), 'fallback')).toBe('CSRF token ausente');
  });

  it('compone un 422 de validación (lista de objetos) en texto', () => {
    const err = axiosLike([
      {
        type: 'missing',
        loc: ['body', 'file'],
        msg: 'Field required',
        input: null,
        url: 'https://errors.pydantic.dev/2.0/v/missing',
      },
    ]);
    expect(errorMessage(err, 'No se pudo subir')).toBe('file: Field required');
  });

  it('une varios errores de validación', () => {
    const err = axiosLike([
      { loc: ['body', 'file_keys'], msg: 'Invalid JSON' },
      { loc: ['body', 'dry_run'], msg: 'value is not a valid boolean' },
    ]);
    expect(errorMessage(err)).toBe('file_keys: Invalid JSON · dry_run: value is not a valid boolean');
  });

  it('usa el fallback si detail no es texto ni lista útil', () => {
    expect(errorMessage(axiosLike({ unexpected: true }), 'No se pudo lanzar.')).toBe(
      'No se pudo lanzar.',
    );
  });

  it('usa el mensaje de Error si no hay detail HTTP', () => {
    expect(errorMessage(new Error('red caída'), 'fallback')).toBe('red caída');
  });

  it('traduce el aborto del stream SSE a una acción clara', () => {
    const msg = errorMessage(new Error('BodyStreamBuffer was aborted'), 'fallback');
    expect(msg).toMatch(/Se cortó la conexión/);
    expect(msg).toMatch(/Actualizar/);
  });
});
