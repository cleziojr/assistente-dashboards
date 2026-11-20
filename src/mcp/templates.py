TEMPLATE_STREAMLIT = '''import streamlit as st
import pandas as pd

st.set_page_config(page_title={titulo!r})
st.title({titulo!r})

dados = {dados_json}
df = pd.DataFrame(dados).set_index({eixo_x!r}) if dados else pd.DataFrame()

{codigo_grafico}
'''

TEMPLATE_BARRAS_VERTICAIS = 'st.bar_chart(df[{eixo_y!r}], x_label={eixo_x!r}, y_label={eixo_y!r})'
TEMPLATE_BARRAS_HORIZONTAIS = 'st.bar_chart(df[{eixo_y!r}], horizontal=True, x_label={eixo_y!r}, y_label={eixo_x!r})'
TEMPLATE_CARTAO = 'st.metric(label={label!r}, value={valor!r})'
