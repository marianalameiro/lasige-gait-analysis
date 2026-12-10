import pandas as pd
import numpy as np
import os

# Caminho da pasta onde estão os ficheiros cortados por hora
pasta_saida = "/Users/marianalameiro/Desktop/free living/saida"

# Verificar se a pasta existe
if not os.path.exists(pasta_saida):
    print("ERRO: A pasta 'saida' não foi encontrada.")
    exit()

# Listar ficheiros na pasta
ficheiros = os.listdir(pasta_saida)

for ficheiro in ficheiros:
    if ficheiro.endswith(".csv"):
        
        caminho = os.path.join(pasta_saida, ficheiro)
        print(f"A processar: {ficheiro}")
        
        # Ler o ficheiro
        df = pd.read_csv(caminho)
        
        # Remover espaços extra nos nomes das colunas
        df.columns = df.columns.str.strip()
        
        # Calcular SVM
        df["SVM"] = np.sqrt(
            df["Accel-X (g)"]**2 +
            df["Accel-Y (g)"]**2 +
            df["Accel-Z (g)"]**2
        )
        
        # Guardar o ficheiro atualizado
        df.to_csv(caminho, index=False)

print("Todos os ficheiros foram processados com sucesso ✔")
