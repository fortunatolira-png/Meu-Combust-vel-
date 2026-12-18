import streamlit as st
import gspread
from google.oauth2.service_account import Credentials
import pandas as pd
from datetime import datetime

st.set_page_config(page_title="Controle de Combustível Pro", page_icon="⛽", layout="wide")
st.title("⛽ Controle de Combustível")

PLANILHA_ID = "1LbOu-IQ2tWwfc3uMdgyPhSLkPw8MpHUM18CNV0suh6M"

@st.cache_resource
def conectar_planilha():
    creds_dict = dict(st.secrets["connections"]["gsheets"])
    creds_dict.pop("spreadsheet", None)
    base = "https://" + "www.googleapis" + ".com/auth/"
    scopes = [base + "spreadsheets", base + "drive"]
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    gc = gspread.authorize(creds)
    return gc.open_by_key(PLANILHA_ID)

planilha = conectar_planilha()
COLS = ["Data", "Carro", "Combustivel", "Odometro", "Litros", "Preco_Litro", "Custo_Total", "Tanque_Cheio", "KM_Rodado", "Consumo_KML"]

def carregar_dados_planilha():
    try:
        aba = planilha.worksheet("Abastecimentos")
        valores = aba.get_all_values(value_render_option="UNFORMATTED_VALUE")
        if len(valores) <= 1:
            return pd.DataFrame(columns=COLS)
        colunas_limpas = [str(c).strip().replace(" ", "_") for c in valores[0]]
        df = pd.DataFrame(valores[1:], columns=colunas_limpas)
        for col in COLS:
            if col not in df.columns:
                df[col] = 0
        df['Data'] = pd.to_datetime(df['Data'], errors='coerce')
        df = df.dropna(subset=['Data'])
        for c in ['Odometro', 'KM_Rodado']:
            df[c] = pd.to_numeric(df[c].astype(str).str.replace(',', '.', regex=False), errors='coerce').fillna(0).astype(int)
        for c in ['Litros', 'Preco_Litro', 'Custo_Total', 'Consumo_KML']:
            df[c] = pd.to_numeric(df[c].astype(str).str.replace(',', '.', regex=False), errors='coerce').fillna(0.0)
        df['Tanque_Cheio'] = df['Tanque_Cheio'].apply(lambda x: str(x).strip().lower() in ['true', '1', 'sim', 'verdadeiro'])
        return df.sort_values(by=['Data', 'Odometro']).reset_index(drop=True)
    except Exception:
        return pd.DataFrame(columns=COLS)

def carregar_veiculos_planilha():
    try:
        aba = planilha.worksheet("Veiculos")
        valores = aba.col_values(1)
        return [v.strip() for v in valores[1:] if v.strip()]
    except Exception:
        return []

def salvar_dados(df_salvar):
    try:
        aba = planilha.worksheet("Abastecimentos")
        df_exp = df_salvar.copy()
        df_exp['Data'] = pd.to_datetime(df_exp['Data']).dt.strftime('%Y-%m-%d')
        df_exp['Tanque_Cheio'] = df_exp['Tanque_Cheio'].apply(lambda x: "Sim" if x in [True, "True", 1, "Sim", "VERDADEIRO"] else "Não")
        linhas = [COLS] + df_exp[COLS].values.tolist()
        aba.clear()
        aba.update(values=linhas, range_name="A1")
        st.session_state.df_dados = df_salvar.copy()
        return True
    except Exception as e:
        st.error(f"Erro ao salvar abastecimento: {repr(e)}")
        return False

def salvar_veiculos(lista_v):
    try:
        aba = planilha.worksheet("Veiculos")
        aba.clear()
        linhas = [["Nome"]] + [[v] for v in lista_v]
        aba.update(values=linhas, range_name="A1")
        st.session_state.veiculos_app = list(lista_v)
        return True
    except Exception as e:
        st.error(f"Erro ao salvar veículos: {repr(e)}")
        return False

if 'df_dados' not in st.session_state:
    st.session_state.df_dados = carregar_dados_planilha()

if 'veiculos_app' not in st.session_state:
    st.session_state.veiculos_app = carregar_veiculos_planilha()

df = st.session_state.df_dados
if not df.empty:
    df['Data'] = pd.to_datetime(df['Data'], errors='coerce')
lista_veiculos = st.session_state.veiculos_app

aba_novo, aba1, aba2, aba3 = st.tabs(["📝 Abastecer", "📊 Relatórios", "📅 Histórico", "🚗 Veículos"])

with aba_novo:
    st.subheader("📝 Registrar Novo Abastecimento")
    if not lista_veiculos:
        st.warning("⚠️ Nenhum veículo cadastrado! Vá na aba **🚗 Veículos** para adicionar seu primeiro carro.")
    else:
        col_a, col_b = st.columns(2)
        with col_a:
            carro_sel = st.selectbox("Veículo", lista_veiculos)
            data = st.date_input("Data", datetime.now(), format="DD/MM/YYYY")
        with col_b:
            comb = st.selectbox("Combustível", ["Gasolina", "Etanol", "Diesel"])
            ult_km = int(df[df['Carro'] == carro_sel]['Odometro'].max()) if (not df.empty and not df[df['Carro'] == carro_sel].empty) else 0
            odometro = st.number_input(f"Odômetro Atual (Último: {ult_km} km)", min_value=0, value=ult_km, step=1)
        col_c, col_d = st.columns(2)
        preco_litro = col_c.number_input("Preço por Litro (R$)", min_value=0.0, step=0.01, format="%.2f")
        custo = col_d.number_input("Valor Total Pago (R$)", min_value=0.0, step=1.0, format="%.2f")
        tanque_cheio = st.checkbox("✅ Completou o Tanque? (Tanque Cheio)", value=True)
        litros_calc = custo / preco_litro if preco_litro > 0 else 0.0
        st.info(f"⛽ Quantidade abastecida: **{litros_calc:.2f} Litros**")
        if st.button("💾 Salvar na Planilha Google", type="primary", use_container_width=True):
            if preco_litro <= 0 or custo <= 0 or odometro <= 0:
                st.error("⚠️ Preencha Odômetro, Preço e Valor Pago corretamente!")
            elif ult_km > 0 and odometro <= ult_km:
                st.error(f"⚠️ O odômetro ({odometro} km) deve ser maior que o anterior ({ult_km} km)!")
            else:
                km_rodado, consumo = 0, 0.0
                if not df.empty:
                    df_c = df[df['Carro'] == carro_sel].reset_index(drop=True)
                    if not df_c.empty:
                        if odometro > df_c['Odometro'].max():
                            km_rodado = odometro - df_c['Odometro'].max()
                        df_tc = df_c[df_c['Tanque_Cheio'] == True]
                        if not df_tc.empty and tanque_cheio:
                            idx_ult = df_tc.index[-1]
                            litros_tot = df_c.loc[idx_ult + 1 :, 'Litros'].sum() + litros_calc
                            km_trecho = odometro - df_c.loc[idx_ult, 'Odometro']
                            if litros_tot > 0 and km_trecho > 0:
                                consumo = km_trecho / litros_tot
                novo = pd.DataFrame([{"Data": pd.to_datetime(str(data)), "Carro": carro_sel, "Combustivel": comb, "Odometro": odometro, "Litros": round(litros_calc, 2), "Preco_Litro": round(preco_litro, 2), "Custo_Total": round(custo, 2), "Tanque_Cheio": tanque_cheio, "KM_Rodado": km_rodado, "Consumo_KML": round(consumo, 2)}])
                df_novo = pd.concat([df, novo], ignore_index=True).sort_values(by=['Data', 'Odometro']).reset_index(drop=True)
                if salvar_dados(df_novo):
                    st.success(f"✅ Abastecimento do **{carro_sel}** salvo!")
                    st.rerun()
with aba1:
    st.subheader("📊 Painel de Desempenho")
    if not lista_veiculos:
        st.info("Cadastre um veículo na aba **🚗 Veículos** para ver os relatórios.")
    else:
        carro_f = st.selectbox("Selecione o veículo:", lista_veiculos, key="filtro_painel")
        df_f = df[df['Carro'] == carro_f].copy() if not df.empty else pd.DataFrame()
        if not df_f.empty:
            tot_gasto, tot_litros, tot_km = df_f['Custo_Total'].sum(), df_f['Litros'].sum(), int(df_f['KM_Rodado'].sum())
            custo_km = (tot_gasto / tot_km) if tot_km > 0 else 0.0
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total Gasto", f"R$ {tot_gasto:,.2f}")
            c2.metric("KM Rodados", f"{tot_km:,} km".replace(",", "."))
            c3.metric("Total Litros", f"{tot_litros:,.1f} L")
            c4.metric("Custo por KM", f"R$ {custo_km:.2f}/km")
            st.divider()
            g1, g2 = st.columns(2)
            with g1:
                st.markdown("#### ⛽ Média de Consumo (km/L)")
                df_vld = df_f[df_f['Consumo_KML'] > 0]
                if not df_vld.empty:
                    medias = df_vld.groupby('Combustivel')['Consumo_KML'].mean()
                    st.bar_chart(medias)
                    for cb, md in medias.items():
                        st.write(f"• **{cb}:** {md:.2f} km/L")
                else:
                    st.info("A média aparecerá após o **2º tanque cheio**.")
            with g2:
                st.markdown("#### 📅 Gastos por Mês (R$)")
                df_f['Mes_Ano'] = df_f['Data'].dt.strftime('%Y-%m')
                st.bar_chart(df_f.groupby('Mes_Ano')['Custo_Total'].sum())
        else:
            st.info(f"Nenhum dado cadastrado para **{carro_f}** ainda.")
    st.divider()
    with st.expander("🧮 Calculadora Rápida: Etanol ou Gasolina?"):
        ce, cg = st.columns(2)
        pe = ce.number_input("Preço do Etanol (R$)", min_value=0.0, step=0.01, format="%.2f", key="calc_eta")
        pg = cg.number_input("Preço da Gasolina (R$)", min_value=0.0, step=0.01, format="%.2f", key="calc_gas")
        if pe > 0 and pg > 0:
            rel = pe / pg
            if rel <= 0.70:
                st.success(f"✅ **Abasteça com ETANOL!** (Relação: {rel*100:.0f}% — abaixo de 70%)")
            else:
                st.warning(f"⛽ **Abasteça com GASOLINA!** (Relação: {rel*100:.0f}% — acima de 70%)")

with aba2:
    st.subheader("📅 Histórico Completo")
    hist_f = st.selectbox("Filtrar por veículo:", ["Todos"] + lista_veiculos)
    if not df.empty:
        df_ex = df.copy()
        df_ex['Data'] = df_ex['Data'].dt.strftime('%d/%m/%Y')
        df_ex['Tanque_Cheio'] = df_ex['Tanque_Cheio'].apply(lambda x: "Sim" if x else "Não")
        if hist_f != "Todos":
            df_ex = df_ex[df_ex['Carro'] == hist_f]
        st.dataframe(df_ex[COLS], use_container_width=True, hide_index=True)

        st.divider()
        st.markdown("#### 🗑️ Excluir Registro")
        df_del = df.copy()
        df_del['Data'] = df_del['Data'].dt.strftime('%d/%m/%Y')
        opcoes = [f"ID {i} | {r['Carro']} - {r['Data']} - {r['Odometro']}km - R$ {r['Custo_Total']:.2f}" for i, r in df_del.iterrows()]
        reg_del = st.selectbox("Escolha o lançamento para apagar:", opcoes, key="sel_del_hist")
        if st.button("🗑️ Apagar Registro Selecionado", type="primary", use_container_width=True, key="btn_del_hist"):
            idx_del = int(reg_del.split(" ")[1])
            if salvar_dados(df.drop(idx_del).reset_index(drop=True)):
                st.success("✅ Registro apagado!")
                st.rerun()
    else:
        st.info("Nenhum abastecimento registrado.")

with aba3:
    st.subheader("🚗 Gerenciar Meus Veículos")
    novo_v = st.text_input("Nome do Novo Veículo (ex: Onix, Strada, Moto):", key="inp_novo_v")
    if st.button("➕ Adicionar Veículo", type="primary", use_container_width=True, key="btn_add_v"):
        nl = novo_v.strip()
        if not nl:
            st.error("Digite o nome do veículo antes de adicionar!")
        elif nl in lista_veiculos:
            st.error("Este veículo já está na lista!")
        else:
            nova_lista = lista_veiculos + [nl]
            if salvar_veiculos(nova_lista):
                st.success(f"✅ Veículo '{nl}' adicionado!")
                st.rerun()

    if lista_veiculos:
        st.divider()
        col_ed, col_rm = st.columns(2)
        with col_ed:
            st.markdown("#### ✏️ Editar Nome")
            v_edit = st.selectbox("Escolha o veículo para renomear:", lista_veiculos, key="sel_edit_v")
            novo_nome_v = st.text_input("Novo nome:", value=v_edit, key="inp_edit_v")
            if st.button("💾 Salvar Novo Nome", use_container_width=True, key="btn_edit_v"):
                nn = novo_nome_v.strip()
                if not nn:
                    st.error("O nome não pode ficar vazio!")
                elif nn != v_edit and nn in lista_veiculos:
                    st.error("Já existe outro veículo com esse nome!")
                else:
                    nova_lista = [nn if x == v_edit else x for x in lista_veiculos]
                    if salvar_veiculos(nova_lista):
                        if not df.empty and v_edit in df['Carro'].values:
                            df_ed = df.copy()
                            df_ed['Carro'] = df_ed['Carro'].replace(v_edit, nn)
                            salvar_dados(df_ed)
                        st.success(f"✅ Renomeado para '{nn}'!")
                        st.rerun()
        with col_rm:
            st.markdown("#### 🗑️ Excluir Veículo")
            v_rem = st.selectbox("Escolha o veículo para remover:", lista_veiculos, key="sel_rem_v")
            if st.button("🗑️ Remover da Lista", use_container_width=True, key="btn_rem_v"):
                nova_lista = [x for x in lista_veiculos if x != v_rem]
                if salvar_veiculos(nova_lista):
                    st.success(f"Veículo '{v_rem}' removido!")
                    st.rerun()
        st.info("📋 **Veículos cadastrados:** " + ", ".join(lista_veiculos))
    else:
        st.info("Nenhum veículo cadastrado ainda. Use o campo acima para adicionar.")
