# App/utils/helpers.py

# Convierte segundos a un formato legible (días, horas, minutos, segundos)
def humanize_age(seconds: float) -> str:
    
    days = seconds // 86400
    seconds %= 86400
    hours = seconds // 3600
    seconds %= 3600
    minutes = seconds // 60
    seconds %= 60

    parts = []

    if days > 0:
        parts.append(f"{int(days)} días")

    if hours > 0:
        parts.append(f"{int(hours)} horas")

    if minutes > 0:
        parts.append(f"{int(minutes)} minutos")

    if seconds > 0:
        parts.append(f"{int(seconds)} segundos")
    
    return ", ".join(parts)