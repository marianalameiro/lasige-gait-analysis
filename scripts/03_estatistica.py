import pandas as pd
import numpy as np
from scipy import stats

def tarefa_3_estatistica():
    # Carregar dados dos pulsos
    df_e = pd.read_csv('dados/raw/30837_leftwrist_freeliving.resampled-002.csv')
    df_d = pd.read_csv('dados/raw/30837_rightwrist_freeliving.resampled-004.csv')
    
    # Limpar colunas e calcular magnitude
    for df in [df_e, df_d]: df.columns = df.columns.str.strip()
    
    mag_e = np.sqrt(df_e['Accel-X (g)']**2 + df_e['Accel-Y (g)']**2 + df_e['Accel-Z (g)']**2)
    mag_d = np.sqrt(df_d['Accel-X (g)']**2 + df_d['Accel-Y (g)']**2 + df_d['Accel-Z (g)']**2)
    
    # Teste-T para amostras independentes
    # Comparamos as médias de aceleração para ver se a diferença é real
    t_stat, p_val = stats.ttest_ind(mag_e.dropna(), mag_d.dropna())
    
    print(f"\n--- TAREFA 3: ANÁLISE ESTATÍSTICA FINAL ---")
    print(f"P-Value: {p_val:.4e}")
    
    if p_val < 0.05:
        print("✅ RESULTADO: A assimetria entre braços é ESTATISTICAMENTE SIGNIFICATIVA.")
    else:
        print("❌ RESULTADO: Não há diferença estatística relevante.")

    # Guardar o veredito final
    with open('resultados/conclusao_estatistica.txt', 'w') as f:
        f.write(f"Veredito Estatistico: {'Significativo' if p_val < 0.05 else 'Nao Significativo'}\n")
        f.write(f"P-Value: {p_val}\n")

tarefa_3_estatistica()
