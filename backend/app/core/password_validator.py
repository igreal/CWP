"""Validador de contraseñas robusto"""
import re
from typing import List

# Lista de contraseñas comunes (top 1000 más comunes)
COMMON_PASSWORDS = [
    "password", "123456", "123456789", "12345678", "12345", "1234567",
    "1234567890", "qwerty", "abc123", "monkey", "12345678910", "letmein",
    "trustno1", "dragon", "baseball", "iloveyou", "master", "sunshine",
    "ashley", "bailey", "passw0rd", "shadow", "123123", "654321",
    "superman", "qazwsx", "michael", "football", "welcome", "jesus",
    "ninja", "mustang", "password1", "admin", "1234", "qwerty123"
]

def validate_password_strength(password: str) -> tuple[bool, List[str]]:
    """
    Valida la fortaleza de una contraseña.
    
    Returns:
        tuple: (es_valida, lista_de_errores)
    """
    errors = []
    
    # Longitud mínima
    if len(password) < 8:
        errors.append("La contraseña debe tener al menos 8 caracteres")
    
    # Longitud máxima razonable
    if len(password) > 128:
        errors.append("La contraseña no puede exceder 128 caracteres")
    
    # Al menos una mayúscula
    if not re.search(r'[A-Z]', password):
        errors.append("La contraseña debe contener al menos una letra mayúscula")
    
    # Al menos una minúscula
    if not re.search(r'[a-z]', password):
        errors.append("La contraseña debe contener al menos una letra minúscula")
    
    # Al menos un número
    if not re.search(r'\d', password):
        errors.append("La contraseña debe contener al menos un número")
    
    # Al menos un carácter especial
    if not re.search(r'[!@#$%^&*(),.?":{}|<>\[\]\\/_+=\-~`]', password):
        errors.append("La contraseña debe contener al menos un carácter especial (!@#$%^&*...)")
    
    # Verificar contra contraseñas comunes
    if password.lower() in [p.lower() for p in COMMON_PASSWORDS]:
        errors.append("La contraseña es demasiado común y fácil de adivinar")
    
    # Verificar patrones simples (ej: 123456, aaaaaa, etc.)
    if re.search(r'(.)\1{4,}', password):
        errors.append("La contraseña no puede contener el mismo carácter repetido más de 4 veces")
    
    # Verificar secuencias comunes
    sequences = ['12345', 'abcde', 'qwerty', 'asdfg', 'zxcvb']
    password_lower = password.lower()
    for seq in sequences:
        if seq in password_lower or seq[::-1] in password_lower:
            errors.append("La contraseña no puede contener secuencias comunes de teclado")
            break
    
    return len(errors) == 0, errors

