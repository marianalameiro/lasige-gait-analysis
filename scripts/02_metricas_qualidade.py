import pandas as pd
import numpy as np
import os

def calcular_estabilidade_simetria(tronco, esq, dir):
    def carregar_e_calcular_mag(caminho):
        df = pd.read_csv(caminho)
        # Limpar nomes de colunas (remover espaços e tabs)
        df.columns = df.columns.str.strip()
        
        # Encontrar as colunas de aceleração de forma flexível
        col_x = [c for c in df.columns if 'Accel-X' in c][0]
        col_y = [c for c in df.columns if 'Accel-Y' in c][0]
        col_z = [c for c in df.columns if 'Accel-Z' in c][0]
        
        mag = np.sqrt(df[col_x]**2 + df[col_y]**2 + df[col_z]**2)
        return mag, len(df)

    try:
        mag_t, len_t = carregar_e_calcular_mag(tronco)
        _, len_e = carregar_e_calcular_mag(esq)
        _, len_d = carregar_e_calcular_mag(dir)
        
        # Estabilidade: Coeficiente de Variação da Magnitude
        cv_estabilidade = (np.std(mag_t) / np.mean(mag_t)) * 100
        
        # Simetria: Rácio de volume de dados entre pulsos
        ratio_simetria = min(len_e, len_d) / max(len_e, len_d)

        print(f"\n--- FECHAMENTO DA TAREFA 1 & 2 (CORRIGIDO) ---")
        print(f"ID PACIENTE: 30837")
        print(f"ESTABILIDADE DE MARCHA (Tronco): {cv_estabilidade:.2f}%")
        print(f"ÍNDICE DE SIMETRIA (0-1): {ratio_simetria:.2f}")

        # Guardar resultados
        os.makedirs('resultados', exist_ok=True)
        with open('resultados/auditoria_final.txt', 'w') as f:
            f.write(f"Estabilidade: {cv_estabilidade:.2f}%\n")
            f.write(f"Simetria: {ratio_simetria:.2f}\n")
            
    except Exception as e:
        print(f"Erro ao processar: {e}")
        print("Dica: Verifica se os ficheiros CSV têm as colunas de aceleração.")

if __name__ == '__main__':
    calcular_estabilidade_simetria(
        'dados/raw/30837_trunk-freeliving.resampled-003.csv',
        'dados/raw/30837_leftwrist_freeliving.resampled-002.csv',
        'dados/raw/30837_rightwrist_freeliving.resampled-004.csv'
    )
