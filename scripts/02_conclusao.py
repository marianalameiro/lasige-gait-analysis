import pandas as pd

df = pd.read_csv('resultados/relatorio_filtrado.csv')

trunk = df[df['Ficheiro'].str.contains('trunk')]['Cadência_Real'].values[0]
left = df[df['Ficheiro'].str.contains('left')]['Cadência_Real'].values[0]
right = df[df['Ficheiro'].str.contains('right')]['Cadência_Real'].values[0]

assimetria = abs(right - left) / ((right + left) / 2) * 100

with open('resultados/CONCLUSAO_MARCHA.txt', 'w') as f:
    f.write("--- RELATÓRIO DE INTERPRETAÇÃO BIOMECÂNICA ---\n\n")
    f.write(f"1. RITMO GLOBAL (Tronco): {trunk} passos/min.\n")
    f.write(f"2. SIMETRIA DOS BRAÇOS: {assimetria:.1f}% de diferença entre pulsos.\n")
    f.write("\n3. NOTAS CLÍNICAS:\n")
    if assimetria > 20:
        f.write("- Alerta: Detetada assimetria significativa no balanço dos braços.\n")
    else:
        f.write("- Marcha considerada simétrica dentro dos parâmetros normais.\n")
    f.write(f"\nDados processados com Filtro Butterworth de 3.0Hz.")

print("\n📝 Conclusão escrita em: resultados/CONCLUSAO_MARCHA.txt")
