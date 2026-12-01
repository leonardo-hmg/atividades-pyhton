# Rodar no terminal:  python -m streamlit run app.py
# Dependências (uma vez): python -m pip install streamlit pandas xlrd openpyxl
from pathlib import Path

import pandas as pd
import streamlit as st

DADOS = Path(__file__).parent / "dados"
REGIOES = ["Norte", "Nordeste", "Sudeste", "Sul", "Centro-Oeste"]

st.set_page_config(page_title="Mulheres no Brasil — IBGE", page_icon=":material/female:", layout="wide")


# ------------------------------------------------------------------ CARREGAR DADOS
# @st.cache_data: lê os arquivos uma vez só (não a cada clique)
@st.cache_data
def carregar_desemprego():
    def ler(ano):
        df = pd.read_csv(DADOS / f"Tabela5-sem_emprego_{ano}.csv", sep=";", decimal=",")
        df.columns = ["sigla", "codigo", "estado", "homens", "mulheres"]
        df["ano"] = ano
        return df

    return pd.concat([ler(2012), ler(2026)], ignore_index=True)


@st.cache_data
def carregar_idhm():
    # arquivo em Windows-1252 (latin-1) e com uma linha de título em cima
    df = pd.read_csv(DADOS / "Tabela4.csv", sep=";", decimal=",", skiprows=1, encoding="cp1252")
    df = df.rename(columns={"Sigla": "sigla", "Estado": "estado"}).drop(columns=df.columns[1])
    df = df.dropna(axis=1, how="all")
    longo = df.melt(id_vars=["sigla", "estado"], var_name="ano", value_name="idhm")
    longo["ano"] = longo["ano"].astype(int)
    return longo


@st.cache_data
def carregar_horas():
    bruto = pd.read_excel(DADOS / "Tabela 1.1.1.xls", engine="xlrd", header=None)
    cor = bruto.iloc[8:41].copy()
    cor.columns = ["uf_regiao", "total", "total_branca", "total_preta_parda",
                   "homem_branca", "homem_preta_parda", "mulher_branca", "mulher_preta_parda"]

    bruto2 = pd.read_excel(DADOS / "Tabela 1.1.2.xls", engine="xlrd", header=None)
    idade = bruto2.iloc[7:40].copy()
    idade.columns = ["uf_regiao", "total", "homem", "mulher",
                     "14-29_total", "14-29_homem", "14-29_mulher",
                     "30-49_total", "30-49_homem", "30-49_mulher",
                     "50-59_total", "50-59_homem", "50-59_mulher",
                     "60+_total", "60+_homem", "60+_mulher"]

    for df in (cor, idade):
        for col in df.columns[1:]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return cor.reset_index(drop=True), idade.reset_index(drop=True)


@st.cache_data
def carregar_formacao():
    bruto = pd.read_excel(DADOS / "Tabela_3_Areas_gerais_de_formacao_na_graduacao.xlsx", header=None)
    areas = {
        "Curso superior (todas as áreas)": [1, 2, 3],
        "Ciência, Tecnologia, Engenharias e Matemática": [4, 5, 6],
        "Educação, Serviços pessoais, Saúde e Bem-estar": [7, 8, 9],
    }
    partes = []
    for area, cols in areas.items():
        df = bruto.iloc[3:36, [0] + cols].copy()
        df.columns = ["uf_regiao", "total", "homens", "mulheres"]
        for col in ["total", "homens", "mulheres"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        df["pct_mulheres"] = (df["mulheres"] / df["total"] * 100).round(2)
        df["area"] = area
        partes.append(df)
    return pd.concat(partes, ignore_index=True)


desemprego = carregar_desemprego()
idhm = carregar_idhm()
horas_cor, horas_idade = carregar_horas()
formacao = carregar_formacao()
estados = sorted(desemprego["estado"].unique())

# ------------------------------------------------------------------ SESSION STATE
if "favoritos" not in st.session_state:
    st.session_state.favoritos = []

# ------------------------------------------------------------------ SIDEBAR
with st.sidebar:
    st.header("Filtros")
    estado = st.selectbox("Estado em destaque", estados, index=estados.index("Minas Gerais"))
    mostrar_tabelas = st.checkbox("Mostrar tabelas de dados", value=False)

    st.divider()
    st.subheader("Estados favoritos")
    if st.button("Adicionar estado em destaque", icon=":material/star:", width="stretch"):
        if estado not in st.session_state.favoritos:
            st.session_state.favoritos.append(estado)
    if st.button("Limpar favoritos", icon=":material/delete:", width="stretch"):
        st.session_state.favoritos = []
    if st.session_state.favoritos:
        st.write(", ".join(st.session_state.favoritos))
    else:
        st.caption("Nenhum favorito ainda. Eles entram como padrão nos gráficos de comparação.")

padrao_comparacao = st.session_state.favoritos or [estado, "São Paulo", "Bahia"]
padrao_comparacao = list(dict.fromkeys(padrao_comparacao))  # tira repetidos

# ------------------------------------------------------------------ CABEÇALHO
st.title("Mulheres no Brasil")
st.markdown(
    "Indicadores do **IBGE** sobre desemprego, desenvolvimento humano, trabalho doméstico e formação superior, "
    "com recorte por sexo. Escolha um estado na barra lateral."
)

aba_desemp, aba_idhm, aba_horas, aba_form = st.tabs(
    ["Desemprego", "IDHM", "Afazeres domésticos", "Formação superior"]
)

# ------------------------------------------------------------------ ABA 1: DESEMPREGO
with aba_desemp:
    st.header("Quem está sem emprego: homens × mulheres")
    st.caption("Percentual de homens e mulheres entre as pessoas desocupadas — 1º trimestre de 2012 e de 2026.")

    linha12 = desemprego.query("estado == @estado and ano == 2012").iloc[0]
    linha26 = desemprego.query("estado == @estado and ano == 2026").iloc[0]

    c1, c2, c3 = st.columns(3)
    c1.metric("Mulheres entre desocupados (2026)", f"{linha26.mulheres:.1f}%",
              delta=f"{linha26.mulheres - linha12.mulheres:+.1f} p.p. desde 2012", delta_color="inverse")
    c2.metric("Homens entre desocupados (2026)", f"{linha26.homens:.1f}%",
              delta=f"{linha26.homens - linha12.homens:+.1f} p.p. desde 2012", delta_color="inverse")
    maioria = "mulheres" if linha26.mulheres > linha26.homens else "homens"
    c3.metric("Maioria entre desocupados (2026)", maioria.capitalize())

    ano = st.radio("Ano", [2012, 2026], index=1, horizontal=True)
    do_ano = desemprego[desemprego["ano"] == ano].set_index("sigla")[["mulheres", "homens"]]
    st.bar_chart(do_ano, stack=True, color=["#c2185b", "#1e6091"], y_label="% dos desocupados")

    variacao = (
        desemprego.pivot(index="estado", columns="ano", values="mulheres")
        .assign(variacao=lambda d: d[2026] - d[2012])
        .sort_values("variacao")
    )
    mulheres_maioria_2026 = (desemprego.query("ano == 2026")["mulheres"] > 50).sum()
    mulheres_maioria_2012 = (desemprego.query("ano == 2012")["mulheres"] > 50).sum()
    st.markdown(
        f"Em 2012 as mulheres eram maioria entre os desocupados em **{mulheres_maioria_2012} de 27** UFs; "
        f"em 2026, em **{mulheres_maioria_2026}**. A maior queda da participação feminina foi em "
        f"**{variacao.index[0]}** ({variacao['variacao'].iloc[0]:+.1f} p.p.) e a maior alta em "
        f"**{variacao.index[-1]}** ({variacao['variacao'].iloc[-1]:+.1f} p.p.)."
    )
    if mostrar_tabelas:
        st.dataframe(variacao.rename(columns={2012: "mulheres 2012 (%)", 2026: "mulheres 2026 (%)",
                                              "variacao": "variação (p.p.)"}).round(1))

# ------------------------------------------------------------------ ABA 2: IDHM
with aba_idhm:
    st.header("Índice de Desenvolvimento Humano (IDHM)")
    anos = sorted(idhm["ano"].unique())
    inicio, fim = st.slider("Período", min_value=min(anos), max_value=max(anos), value=(2010, max(anos)))
    escolhidos = st.multiselect("Estados para comparar", estados, default=padrao_comparacao)

    periodo = idhm[idhm["ano"].between(inicio, fim)]
    serie_estado = periodo[periodo["estado"] == estado].set_index("ano")["idhm"]

    c1, c2, c3 = st.columns(3)
    c1.metric(f"IDHM {estado} ({serie_estado.index.max()})", f"{serie_estado.iloc[-1]:.3f}",
              delta=f"{serie_estado.iloc[-1] - serie_estado.iloc[0]:+.3f} desde {serie_estado.index.min()}")
    ultimo = periodo[periodo["ano"] == periodo["ano"].max()].sort_values("idhm", ascending=False)
    posicao = ultimo["estado"].tolist().index(estado) + 1
    c2.metric(f"Posição no ranking ({periodo['ano'].max()})", f"{posicao}º de 27")
    c3.metric("Média das UFs", f"{ultimo['idhm'].mean():.3f}")

    if escolhidos:
        grafico = periodo[periodo["estado"].isin(escolhidos)].pivot(index="ano", columns="estado", values="idhm")
        st.line_chart(grafico, y_label="IDHM")
    else:
        st.info("Escolha pelo menos um estado para ver o gráfico.")

    if mostrar_tabelas:
        st.dataframe(periodo.pivot(index="estado", columns="ano", values="idhm"))

# ------------------------------------------------------------------ ABA 3: AFAZERES
with aba_horas:
    st.header("Horas semanais em afazeres domésticos e cuidados")
    st.caption("PNAD Contínua 2022 — pessoas de 14 anos ou mais.")

    linha = horas_idade[horas_idade["uf_regiao"] == estado].iloc[0]
    brasil = horas_idade[horas_idade["uf_regiao"] == "Brasil"].iloc[0]
    c1, c2, c3 = st.columns(3)
    c1.metric(f"Mulheres em {estado}", f"{linha.mulher:.1f} h",
              delta=f"{linha.mulher - brasil.mulher:+.1f} h vs Brasil", delta_color="inverse")
    c2.metric(f"Homens em {estado}", f"{linha.homem:.1f} h",
              delta=f"{linha.homem - brasil.homem:+.1f} h vs Brasil", delta_color="off")
    c3.metric("Mulheres trabalham a mais", f"{(linha.mulher / linha.homem - 1) * 100:.0f}%")

    recorte = st.radio("Ver por", ["Cor ou raça", "Faixa de idade"], horizontal=True)
    if recorte == "Cor ou raça":
        cor_estado = horas_cor[horas_cor["uf_regiao"] == estado].iloc[0]
        dados = pd.DataFrame(
            {"Homens": [cor_estado.homem_branca, cor_estado.homem_preta_parda],
             "Mulheres": [cor_estado.mulher_branca, cor_estado.mulher_preta_parda]},
            index=["Branca", "Preta ou parda"],
        )
    else:
        faixas = ["14-29", "30-49", "50-59", "60+"]
        dados = pd.DataFrame(
            {"Homens": [linha[f"{f}_homem"] for f in faixas],
             "Mulheres": [linha[f"{f}_mulher"] for f in faixas]},
            index=[f"{f} anos" for f in faixas],
        )
    st.bar_chart(dados, stack=False, color=["#1e6091", "#c2185b"], y_label="horas por semana")

    st.subheader("Todas as UFs")
    so_ufs = horas_idade[~horas_idade["uf_regiao"].isin(["Brasil"] + REGIOES)]
    st.bar_chart(so_ufs.set_index("uf_regiao")[["homem", "mulher"]].rename(
        columns={"homem": "Homens", "mulher": "Mulheres"}),
        stack=False, color=["#1e6091", "#c2185b"], y_label="horas por semana", x_label="")
    if mostrar_tabelas:
        st.dataframe(horas_cor.round(2))

# ------------------------------------------------------------------ ABA 4: FORMAÇÃO
with aba_form:
    st.header("Mulheres com curso superior")
    st.caption("Censo Demográfico 2022 — pessoas com nível superior completo, por área geral de formação.")

    area = st.selectbox("Área de formação", formacao["area"].unique())
    da_area = formacao[formacao["area"] == area]
    linha = da_area[da_area["uf_regiao"] == estado].iloc[0]
    br = da_area[da_area["uf_regiao"] == "Brasil"].iloc[0]

    c1, c2, c3 = st.columns(3)
    c1.metric(f"Mulheres em {estado}", f"{linha.pct_mulheres:.1f}%",
              delta=f"{linha.pct_mulheres - br.pct_mulheres:+.1f} p.p. vs Brasil")
    c2.metric("Mulheres formadas", f"{int(linha.mulheres):,}".replace(",", "."))
    c3.metric("Homens formados", f"{int(linha.homens):,}".replace(",", "."))

    nivel = st.radio("Comparar", ["Estados", "Regiões"], horizontal=True, key="nivel_formacao")
    if nivel == "Regiões":
        filtro = da_area[da_area["uf_regiao"].isin(REGIOES)]
    else:
        filtro = da_area[~da_area["uf_regiao"].isin(["Brasil"] + REGIOES)]
    st.bar_chart(filtro.set_index("uf_regiao")["pct_mulheres"].sort_values(ascending=False),
                 y_label="% de mulheres", x_label="", sort="-pct_mulheres", color="#c2185b")

    resumo = formacao[formacao["uf_regiao"] == "Brasil"].set_index("area")["pct_mulheres"]
    st.markdown(
        "No Brasil, as mulheres são **{:.0f}%** de quem tem curso superior, mas só **{:.0f}%** em Ciência, "
        "Tecnologia, Engenharias e Matemática, contra **{:.0f}%** em Educação, Saúde e Bem-estar.".format(*resumo.values)
    )
    if mostrar_tabelas:
        st.dataframe(da_area.drop(columns="area"), hide_index=True)
