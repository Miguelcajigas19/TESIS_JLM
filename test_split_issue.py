import re

# Simular nombre real de la base de datos
nombre = "0702030101 -  Aula Pregrado-301"
nombre_lower = nombre.lower()

print(f"Nombre original: [{nombre}]")
print(f"Nombre lower: [{nombre_lower}]")
print()

# Método actual
partes = nombre_lower.split("-")
print(f"Partes con split('-'): {partes}")
print(f"Cantidad de partes: {len(partes)}")
print(f"Última parte [-1]: [{partes[-1]}]")
print(f"Última parte stripped: [{partes[-1].strip()}]")
print()

# Búsqueda con "aula 301"
search_term = "aula 301"
search_numbers = re.findall(r'\d+', search_term)
print(f"Búsqueda: '{search_term}'")
print(f"Números encontrados: {search_numbers}")
print(f"Último número [-1]: {search_numbers[-1]}")
print()

numero_aula = partes[-1].strip()
search_num = search_numbers[-1]
print(f"¿'{numero_aula}' termina con '{search_num}'? {numero_aula.endswith(search_num)}")
print()

# Búsqueda con solo "301"
search_term2 = "301"
search_numbers2 = re.findall(r'\d+', search_term2)
print(f"Búsqueda: '{search_term2}'")
print(f"Números encontrados: {search_numbers2}")
if search_numbers2:
    search_num2 = search_numbers2[-1]
    print(f"¿'{numero_aula}' termina con '{search_num2}'? {numero_aula.endswith(search_num2)}")
