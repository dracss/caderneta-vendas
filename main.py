# -*- coding: utf-8 -*-
"""Caderneta de Vendas: gerenciador de contas de clientes para vendedor
autônomo (roupas, cosméticos, joias etc.). Kivy, roda no Android."""
import os
import shutil
import sqlite3
import time
import zipfile
from datetime import date

from kivy.app import App
from kivy.clock import Clock, mainthread
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.metrics import dp, sp
from kivy.properties import (BooleanProperty, ListProperty, NumericProperty,
                             ObjectProperty, StringProperty)
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import NoTransition, Screen, ScreenManager
from kivy.utils import get_color_from_hex, platform

import db
from db import data_br, data_iso, fmt, fmt_num, hoje, reais_para_centavos

ANDROID = platform == "android"

CORES = ["#7B1FA2", "#C2185B", "#D81B60", "#E64A19", "#00897B", "#1E88E5",
         "#3949AB", "#2E7D32", "#6D4C41", "#455A64", "#AD1457", "#000000"]
VERMELHO = "#C62828"
VERDE = "#2E7D32"
LARANJA = "#EF6C00"
CINZA = "#616161"

KV = r"""
#:import hx kivy.utils.get_color_from_hex
#:import dp kivy.metrics.dp

<Label>:
    color: hx('#212121')

<SpinnerOption>:
    background_normal: ''
    background_color: hx('#FFFFFF')
    color: hx('#212121')
    height: dp(48)
    font_size: '16sp'

<Botao@Button>:
    background_normal: ''
    background_down: ''
    background_color: app.cor if self.state == 'normal' else app.cor_escura
    color: 1, 1, 1, 1
    bold: True
    font_size: '16sp'
    size_hint_y: None
    height: dp(50)
    halign: 'center'
    text_size: self.width - dp(8), None

<BotaoSec@Button>:
    background_normal: ''
    background_down: ''
    background_color: hx('#FFFFFF') if self.state == 'normal' else hx('#EEEEEE')
    color: app.cor
    bold: True
    font_size: '15sp'
    size_hint_y: None
    height: dp(46)
    halign: 'center'
    text_size: self.width - dp(8), None
    canvas.after:
        Color:
            rgba: app.cor
        Line:
            rounded_rectangle: self.x + 1, self.y + 1, self.width - 2, self.height - 2, dp(6)
            width: 1.1

<BotaoPerigo@Button>:
    background_normal: ''
    background_color: hx('#FFFFFF')
    color: hx('#C62828')
    font_size: '15sp'
    size_hint_y: None
    height: dp(46)

<Aba@ToggleButton>:
    background_normal: ''
    background_down: ''
    background_color: app.cor if self.state == 'down' else hx('#FFFFFF')
    color: (1, 1, 1, 1) if self.state == 'down' else app.cor
    bold: True
    font_size: '14sp'
    size_hint_y: None
    height: dp(42)
    allow_no_selection: False

<Campo@TextInput>:
    multiline: False
    write_tab: False
    size_hint_y: None
    height: dp(48)
    font_size: '17sp'
    padding: dp(10), (self.height - self.line_height) / 2
    background_normal: ''
    background_active: ''
    background_color: hx('#FFFFFF')
    cursor_color: app.cor
    canvas.after:
        Color:
            rgba: app.cor if self.focus else hx('#BDBDBD')
        Line:
            rectangle: self.x, self.y, self.width, self.height
            width: 1.2 if self.focus else 1

<CampoData@Button>:
    background_normal: ''
    background_down: ''
    background_color: hx('#FFFFFF') if self.state == 'normal' else hx('#EDE7F6')
    color: hx('#212121')
    font_size: '17sp'
    size_hint_y: None
    height: dp(48)
    halign: 'left'
    valign: 'middle'
    text_size: self.size
    padding: dp(12), 0, dp(50), 0
    on_release: app.escolher_data(self)
    canvas.after:
        Color:
            rgba: hx('#BDBDBD')
        Line:
            rectangle: self.x, self.y, self.width, self.height
        Color:
            rgba: app.cor
        Line:
            rounded_rectangle: self.right - dp(36), self.center_y - dp(10), dp(24), dp(21), dp(3)
            width: 1.3
        Rectangle:
            pos: self.right - dp(36), self.center_y + dp(4)
            size: dp(24), dp(7)
        Rectangle:
            pos: self.right - dp(31), self.center_y - dp(5)
            size: dp(4), dp(4)
        Rectangle:
            pos: self.right - dp(26), self.center_y - dp(5)
            size: dp(4), dp(4)
        Rectangle:
            pos: self.right - dp(21), self.center_y - dp(5)
            size: dp(4), dp(4)

<CampoTexto@TextInput>:
    multiline: True
    size_hint_y: None
    height: dp(90)
    font_size: '16sp'
    padding: dp(10), dp(10)
    background_normal: ''
    background_active: ''
    background_color: hx('#FFFFFF')
    canvas.after:
        Color:
            rgba: app.cor if self.focus else hx('#BDBDBD')
        Line:
            rectangle: self.x, self.y, self.width, self.height

<Escolha@Spinner>:
    background_normal: ''
    background_color: hx('#FFFFFF')
    color: hx('#212121')
    font_size: '16sp'
    size_hint_y: None
    height: dp(48)
    option_cls: 'SpinnerOption'
    canvas.after:
        Color:
            rgba: hx('#BDBDBD')
        Line:
            rectangle: self.x, self.y, self.width, self.height

<Rotulo@Label>:
    size_hint_y: None
    text_size: self.width, None
    height: self.texture_size[1] + dp(4)
    halign: 'left'
    font_size: '15sp'
    color: hx('#424242')

<Titulo@Label>:
    size_hint_y: None
    text_size: self.width, None
    height: self.texture_size[1] + dp(14)
    halign: 'left'
    valign: 'bottom'
    font_size: '17sp'
    bold: True
    color: app.cor

<Cartao@BoxLayout>:
    orientation: 'vertical'
    size_hint_y: None
    height: self.minimum_height
    padding: dp(14)
    spacing: dp(8)
    canvas.before:
        Color:
            rgba: 1, 1, 1, 1
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(10)]

<Coluna@GridLayout>:
    cols: 1
    size_hint_y: None
    height: self.minimum_height
    padding: dp(12)
    spacing: dp(10)

<BarraTopo>:
    size_hint_y: None
    height: dp(56)
    padding: dp(4), 0, dp(12), 0
    spacing: dp(4)
    canvas.before:
        Color:
            rgba: app.cor
        Rectangle:
            pos: self.pos
            size: self.size
    Button:
        text: '<'
        font_size: '26sp'
        bold: True
        size_hint_x: None
        width: dp(52)
        background_normal: ''
        background_color: 0, 0, 0, 0
        color: 1, 1, 1, 1
        on_release: app.voltar()
    Label:
        text: root.titulo
        color: 1, 1, 1, 1
        bold: True
        font_size: '19sp'
        text_size: self.size
        halign: 'left'
        valign: 'middle'
        shorten: True
        shorten_from: 'right'

<Linha>:
    size_hint_y: None
    height: dp(68)
    padding: dp(14), dp(6)
    spacing: dp(8)
    canvas.before:
        Color:
            rgba: (hx('#FFFFFF') if self.state == 'normal' else hx('#EDE7F6'))
        Rectangle:
            pos: self.pos
            size: self.size
        Color:
            rgba: hx('#EEEEEE')
        Line:
            points: self.x + dp(12), self.y, self.right - dp(12), self.y
        Color:
            rgba: hx(root.cor_dir) if root.faixa else (0, 0, 0, 0)
        Rectangle:
            pos: self.x, self.y + dp(8)
            size: dp(4), self.height - dp(16)
    BoxLayout:
        orientation: 'vertical'
        Label:
            text: root.titulo
            font_size: '16sp'
            bold: True
            color: hx('#212121')
            text_size: self.size
            halign: 'left'
            valign: 'bottom'
            shorten: True
            shorten_from: 'right'
        Label:
            text: root.sub
            font_size: '13sp'
            color: hx('#757575')
            text_size: self.size
            halign: 'left'
            valign: 'top'
            shorten: True
            shorten_from: 'right'
    BoxLayout:
        orientation: 'vertical'
        size_hint_x: None
        width: dp(118)
        Label:
            text: root.direita
            font_size: '16sp'
            bold: True
            color: hx(root.cor_dir)
            text_size: self.size
            halign: 'right'
            valign: 'bottom'
        Label:
            text: root.direita2
            font_size: '12sp'
            color: hx(root.cor_dir)
            text_size: self.size
            halign: 'right'
            valign: 'top'

<Lista@RecycleView>:
    viewclass: 'Linha'
    bar_width: dp(4)
    RecycleBoxLayout:
        default_size: None, dp(68)
        default_size_hint: 1, None
        size_hint_y: None
        height: self.minimum_height
        orientation: 'vertical'

<CardValor>:
    orientation: 'vertical'
    size_hint_y: None
    height: dp(84)
    padding: dp(12), dp(8)
    canvas.before:
        Color:
            rgba: (1, 1, 1, 1) if self.state == 'normal' else hx('#EDE7F6')
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(10)]
    Label:
        text: root.titulo
        font_size: '13sp'
        color: hx('#757575')
        text_size: self.size
        halign: 'left'
        valign: 'middle'
    Label:
        text: root.valor
        font_size: '20sp'
        bold: True
        color: hx(root.cor_valor)
        text_size: self.size
        halign: 'left'
        valign: 'middle'
        shorten: True
    Label:
        text: root.detalhe
        font_size: '12sp'
        color: hx('#9E9E9E')
        text_size: self.size
        halign: 'left'
        valign: 'middle'

<BotaoMenu@Button>:
    background_normal: ''
    background_down: ''
    background_color: app.cor if self.state == 'normal' else app.cor_escura
    color: 1, 1, 1, 1
    bold: True
    font_size: '16sp'
    size_hint_y: None
    height: dp(64)
    halign: 'center'
    valign: 'middle'
    text_size: self.width - dp(10), None

#  ------------------------------------------------------------- telas

<TelaInicio>:
    BoxLayout:
        orientation: 'vertical'
        BoxLayout:
            size_hint_y: None
            height: dp(96)
            padding: dp(14), dp(10)
            spacing: dp(12)
            canvas.before:
                Color:
                    rgba: app.cor
                Rectangle:
                    pos: self.pos
                    size: self.size
            Image:
                source: app.logo
                size_hint_x: None
                width: dp(72) if app.logo else 0
                opacity: 1 if app.logo else 0
                fit_mode: 'contain'
            BoxLayout:
                orientation: 'vertical'
                Label:
                    text: app.negocio
                    color: 1, 1, 1, 1
                    bold: True
                    font_size: '21sp'
                    text_size: self.size
                    halign: 'left'
                    valign: 'bottom'
                    shorten: True
                Label:
                    text: app.subtitulo
                    color: 1, 1, 1, .85
                    font_size: '14sp'
                    text_size: self.size
                    halign: 'left'
                    valign: 'top'
                    shorten: True
        ScrollView:
            do_scroll_x: False
            Coluna:
                GridLayout:
                    cols: 2
                    spacing: dp(10)
                    size_hint_y: None
                    height: self.minimum_height
                    CardValor:
                        id: c_receber
                        titulo: 'A receber'
                        on_release: app.ir('parcelas', filtro='abertas')
                    CardValor:
                        id: c_atraso
                        titulo: 'Em atraso'
                        cor_valor: '#C62828'
                        on_release: app.ir('parcelas', filtro='atrasadas')
                    CardValor:
                        id: c_vendas
                        titulo: 'Vendido no mês'
                        on_release: app.ir('vendas')
                    CardValor:
                        id: c_recebido
                        titulo: 'Recebido no mês'
                        cor_valor: '#2E7D32'
                        on_release: app.ir('relatorio', tipo='recebimentos')
                GridLayout:
                    cols: 2
                    spacing: dp(10)
                    size_hint_y: None
                    height: self.minimum_height
                    BotaoMenu:
                        text: '+ Nova venda'
                        on_release: app.ir('nova_venda')
                    BotaoMenu:
                        text: 'Receber parcela'
                        on_release: app.ir('parcelas', filtro='atrasadas')
                    BotaoMenu:
                        text: 'Clientes'
                        on_release: app.ir('clientes')
                    BotaoMenu:
                        text: 'Vendas'
                        on_release: app.ir('vendas')
                    BotaoMenu:
                        text: 'Relatórios'
                        on_release: app.ir('relatorios')
                    BotaoMenu:
                        text: 'Configurações'
                        on_release: app.ir('config')
                Titulo:
                    text: 'Próximos vencimentos e atrasos'
                BoxLayout:
                    id: lista_venc
                    orientation: 'vertical'
                    size_hint_y: None
                    height: self.minimum_height

<TelaClientes>:
    BoxLayout:
        orientation: 'vertical'
        BarraTopo:
            titulo: 'Clientes'
        BoxLayout:
            size_hint_y: None
            height: dp(64)
            padding: dp(10), dp(8)
            Campo:
                id: busca
                hint_text: 'Buscar por nome ou telefone'
                on_text: root.atualizar()
        Label:
            id: resumo
            size_hint_y: None
            height: dp(24)
            font_size: '13sp'
            color: hx('#757575')
        Lista:
            id: lista
        BoxLayout:
            size_hint_y: None
            height: dp(70)
            padding: dp(10)
            Botao:
                text: '+ Novo cliente'
                on_release: app.ir('cliente_form', cid=None)

<TelaClienteForm>:
    BoxLayout:
        orientation: 'vertical'
        BarraTopo:
            titulo: 'Editar cliente' if root.cid else 'Novo cliente'
        ScrollView:
            Coluna:
                Rotulo:
                    text: 'Nome *'
                Campo:
                    id: nome
                Rotulo:
                    text: 'Telefone / WhatsApp'
                Campo:
                    id: telefone
                    input_type: 'tel'
                    hint_text: '(85) 99999-9999'
                Rotulo:
                    text: 'Endereço'
                Campo:
                    id: endereco
                Rotulo:
                    text: 'Observações'
                CampoTexto:
                    id: obs
                Widget:
                    size_hint_y: None
                    height: dp(6)
                Botao:
                    text: 'Salvar'
                    on_release: root.salvar()
                BotaoPerigo:
                    text: 'Excluir cliente' if root.cid else ''
                    opacity: 1 if root.cid else 0
                    disabled: not root.cid
                    on_release: root.excluir()

<TelaCliente>:
    BoxLayout:
        orientation: 'vertical'
        BarraTopo:
            titulo: root.nome
        ScrollView:
            Coluna:
                Cartao:
                    Rotulo:
                        id: info
                        markup: True
                    Label:
                        id: saldo
                        size_hint_y: None
                        height: dp(36)
                        font_size: '24sp'
                        bold: True
                        text_size: self.size
                        halign: 'left'
                        valign: 'middle'
                        markup: True
                Botao:
                    text: 'Receber pagamento'
                    height: dp(54)
                    on_release: app.receber_cliente(root.cid)
                GridLayout:
                    cols: 2
                    spacing: dp(8)
                    size_hint_y: None
                    height: self.minimum_height
                    Botao:
                        text: '+ Nova venda'
                        on_release: app.ir('nova_venda', cid=root.cid)
                    Botao:
                        text: 'Cobrar no WhatsApp'
                        on_release: root.cobrar()
                    BotaoSec:
                        text: 'Extrato'
                        on_release: app.ir('relatorio', tipo='cliente', cid=root.cid)
                    BotaoSec:
                        text: 'Editar dados'
                        on_release: app.ir('cliente_form', cid=root.cid)
                Titulo:
                    text: 'Parcelas em aberto'
                BoxLayout:
                    id: abertas
                    orientation: 'vertical'
                    size_hint_y: None
                    height: self.minimum_height
                Titulo:
                    text: 'Compras'
                BoxLayout:
                    id: compras
                    orientation: 'vertical'
                    size_hint_y: None
                    height: self.minimum_height

<LinhaItem>:
    size_hint_y: None
    height: dp(56)
    padding: dp(10), dp(4)
    spacing: dp(6)
    canvas.before:
        Color:
            rgba: 1, 1, 1, 1
        Rectangle:
            pos: self.pos
            size: self.size
    Label:
        text: root.texto
        markup: True
        font_size: '15sp'
        text_size: self.size
        halign: 'left'
        valign: 'middle'
        max_lines: 2
    Label:
        text: root.valor
        bold: True
        size_hint_x: None
        width: dp(100)
        text_size: self.size
        halign: 'right'
        valign: 'middle'
    Button:
        text: 'X'
        size_hint_x: None
        width: dp(44)
        background_normal: ''
        background_color: hx('#FFEBEE')
        color: hx('#C62828')
        bold: True
        on_release: root.remover()

<TelaNovaVenda>:
    BoxLayout:
        orientation: 'vertical'
        BarraTopo:
            titulo: 'Nova venda'
        ScrollView:
            id: rolagem
            Coluna:
                Rotulo:
                    text: 'Cliente *'
                BotaoSec:
                    id: bt_cliente
                    text: root.cliente_nome or 'Toque para escolher o cliente'
                    on_release: root.escolher_cliente()
                Rotulo:
                    text: 'Data da venda'
                CampoData:
                    id: data
                Cartao:
                    Titulo:
                        text: 'Adicionar produto'
                    Campo:
                        id: desc
                        hint_text: 'Descrição (ex.: Blusa de renda M)'
                    Escolha:
                        id: cat
                        text: 'Categoria'
                    BoxLayout:
                        size_hint_y: None
                        height: dp(70)
                        spacing: dp(8)
                        BoxLayout:
                            orientation: 'vertical'
                            size_hint_x: .35
                            Rotulo:
                                text: 'Qtd.'
                                font_size: '13sp'
                            Campo:
                                id: qtd
                                text: '1'
                                input_filter: 'float'
                                input_type: 'number'
                        BoxLayout:
                            orientation: 'vertical'
                            Rotulo:
                                text: 'Valor unitário (R$)'
                                font_size: '13sp'
                            Campo:
                                id: unit
                                hint_text: '0,00'
                                input_type: 'number'
                                on_text_validate: root.add_item()
                    Botao:
                        text: 'Adicionar à venda'
                        on_release: root.add_item()
                BoxLayout:
                    id: itens
                    orientation: 'vertical'
                    size_hint_y: None
                    height: self.minimum_height
                    spacing: dp(1)
                BoxLayout:
                    size_hint_y: None
                    height: dp(70)
                    spacing: dp(8)
                    BoxLayout:
                        orientation: 'vertical'
                        Rotulo:
                            text: 'Desconto (R$)'
                            font_size: '13sp'
                        Campo:
                            id: desconto
                            hint_text: '0,00'
                            input_type: 'number'
                            on_text: root.recalcular()
                    Label:
                        text: root.txt_total
                        markup: True
                        font_size: '16sp'
                        text_size: self.size
                        halign: 'right'
                        valign: 'middle'
                Rotulo:
                    text: 'Forma de pagamento'
                BoxLayout:
                    size_hint_y: None
                    height: dp(42)
                    spacing: dp(6)
                    Aba:
                        id: ab_avista
                        text: 'À vista'
                        group: 'forma'
                        state: 'down'
                        on_state: root.parcelado = (self.state != 'down')
                    Aba:
                        id: ab_parc
                        text: 'Parcelado / fiado'
                        group: 'forma'
                Rotulo:
                    text: 'Meio de pagamento' + (' da entrada' if root.parcelado else '')
                Escolha:
                    id: meio
                    text: 'Dinheiro'
                BoxLayout:
                    id: caixa_parc
                    orientation: 'vertical'
                    size_hint_y: None
                    height: self.minimum_height
                Cartao:
                    id: card_parc
                    BoxLayout:
                        size_hint_y: None
                        height: dp(70)
                        spacing: dp(8)
                        BoxLayout:
                            orientation: 'vertical'
                            Rotulo:
                                text: 'Entrada (R$)'
                                font_size: '13sp'
                            Campo:
                                id: entrada
                                hint_text: '0,00'
                                input_type: 'number'
                                on_text: root.recalcular()
                        BoxLayout:
                            orientation: 'vertical'
                            Rotulo:
                                text: 'Nº de parcelas'
                                font_size: '13sp'
                            Escolha:
                                id: nparc
                                text: '2'
                                values: [str(i) for i in range(1, 25)]
                                on_text: root.regerar_vencs()
                    Rotulo:
                        text: 'Data do 1º vencimento'
                        font_size: '13sp'
                    CampoData:
                        id: venc
                        on_text: root.regerar_vencs()
                    Rotulo:
                        id: previa
                        markup: True
                    BoxLayout:
                        id: lista_parc
                        orientation: 'vertical'
                        size_hint_y: None
                        height: self.minimum_height
                        spacing: dp(4)
                Rotulo:
                    text: 'Observação (opcional)'
                Campo:
                    id: obs
                Widget:
                    size_hint_y: None
                    height: dp(4)
                Botao:
                    text: 'Salvar venda'
                    height: dp(56)
                    on_release: root.salvar()
                Widget:
                    size_hint_y: None
                    height: dp(20)

<TelaVenda>:
    BoxLayout:
        orientation: 'vertical'
        BarraTopo:
            titulo: 'Venda nº %d' % root.vid if root.vid else 'Venda'
        ScrollView:
            Coluna:
                Cartao:
                    Rotulo:
                        id: info
                        markup: True
                        font_size: '16sp'
                Titulo:
                    text: 'Produtos'
                Cartao:
                    Rotulo:
                        id: itens
                        markup: True
                Titulo:
                    text: 'Pagamentos (toque para dar baixa)'
                BoxLayout:
                    id: parcelas
                    orientation: 'vertical'
                    size_hint_y: None
                    height: self.minimum_height
                Botao:
                    text: 'Emitir cupom de venda'
                    on_release: app.ir('cupom', vid=root.vid)
                BotaoSec:
                    text: 'Ver cliente'
                    on_release: app.ir('cliente', cid=root.cid)
                BotaoPerigo:
                    text: 'Excluir esta venda'
                    on_release: root.excluir()

<TelaParcelas>:
    BoxLayout:
        orientation: 'vertical'
        BarraTopo:
            titulo: 'Receber parcelas'
        GridLayout:
            cols: 4
            size_hint_y: None
            height: dp(54)
            padding: dp(6)
            spacing: dp(4)
            Aba:
                id: f_atrasadas
                text: 'Atrasadas'
                group: 'filtro'
                on_press: root.mudar('atrasadas')
            Aba:
                id: f_semana
                text: '7 dias'
                group: 'filtro'
                on_press: root.mudar('semana')
            Aba:
                id: f_abertas
                text: 'Abertas'
                group: 'filtro'
                on_press: root.mudar('abertas')
            Aba:
                id: f_pagas
                text: 'Pagas'
                group: 'filtro'
                on_press: root.mudar('pagas')
        Label:
            id: resumo
            size_hint_y: None
            height: dp(30)
            font_size: '15sp'
            bold: True
            markup: True
        Lista:
            id: lista

<TelaVendas>:
    BoxLayout:
        orientation: 'vertical'
        BarraTopo:
            titulo: 'Vendas'
        GridLayout:
            cols: 3
            size_hint_y: None
            height: dp(54)
            padding: dp(6)
            spacing: dp(4)
            Aba:
                text: 'Hoje'
                group: 'pv'
                on_press: root.periodo('hoje')
            Aba:
                id: p_mes
                text: 'Este mês'
                group: 'pv'
                on_press: root.periodo('mes')
            Aba:
                text: 'Mês passado'
                group: 'pv'
                on_press: root.periodo('anterior')
        BoxLayout:
            size_hint_y: None
            height: dp(56)
            padding: dp(6), dp(4)
            spacing: dp(6)
            CampoData:
                id: d1
            CampoData:
                id: d2
            Botao:
                text: 'OK'
                size_hint_x: None
                width: dp(60)
                height: dp(48)
                on_release: root.atualizar()
        Label:
            id: resumo
            size_hint_y: None
            height: dp(30)
            font_size: '15sp'
            bold: True
            markup: True
        Lista:
            id: lista

<TelaRelatorios>:
    BoxLayout:
        orientation: 'vertical'
        BarraTopo:
            titulo: 'Relatórios'
        ScrollView:
            Coluna:
                Titulo:
                    text: 'Situação atual'
                Botao:
                    text: 'Relatório geral'
                    on_release: app.ir('relatorio', tipo='geral')
                Botao:
                    text: 'Contas a receber (parcelas em aberto)'
                    on_release: app.ir('relatorio', tipo='aberto')
                Botao:
                    text: 'Extrato por cliente'
                    on_release: root.por_cliente()
                Titulo:
                    text: 'Por período'
                BoxLayout:
                    size_hint_y: None
                    height: dp(48)
                    spacing: dp(6)
                    CampoData:
                        id: d1
                    CampoData:
                        id: d2
                Botao:
                    text: 'Vendas no período'
                    on_release: root.periodo('vendas')
                Botao:
                    text: 'Recebimentos no período'
                    on_release: root.periodo('recebimentos')
                Titulo:
                    text: 'Planilhas (abrem no Excel ou Google Planilhas)'
                BotaoSec:
                    text: 'Exportar vendas do período'
                    on_release: root.planilha('vendas')
                BotaoSec:
                    text: 'Exportar todas as parcelas'
                    on_release: root.planilha('parcelas')
                BotaoSec:
                    text: 'Exportar clientes'
                    on_release: root.planilha('clientes')

<TelaRelatorio>:
    BoxLayout:
        orientation: 'vertical'
        BarraTopo:
            titulo: 'Relatório'
        ScrollView:
            do_scroll_x: False
            BoxLayout:
                size_hint_y: None
                height: txt.height + dp(24)
                padding: dp(12)
                canvas.before:
                    Color:
                        rgba: 1, 1, 1, 1
                    Rectangle:
                        pos: self.pos
                        size: self.size
                Label:
                    id: txt
                    font_name: 'RobotoMono-Regular'
                    font_size: max(dp(9), min(sp(15), self.width / 24.5))
                    size_hint_y: None
                    text_size: self.width, None
                    height: self.texture_size[1]
                    halign: 'left'
                    color: hx('#212121')
        BoxLayout:
            size_hint_y: None
            height: dp(92)
            padding: dp(8), dp(2), dp(8), dp(8)
            spacing: dp(2)
            orientation: 'vertical'
            canvas.before:
                Color:
                    rgba: hx('#FFFFFF')
                Rectangle:
                    pos: self.pos
                    size: self.size
            Label:
                text: 'Enviar como:'
                font_size: '13sp'
                color: hx('#757575')
                size_hint_y: None
                height: dp(26)
                text_size: self.size
                halign: 'left'
                valign: 'middle'
            BoxLayout:
                spacing: dp(8)
                Botao:
                    text: 'PDF'
                    on_release: root.pdf()
                BotaoSec:
                    text: 'Imagem'
                    height: dp(50)
                    on_release: root.imagem()
                BotaoSec:
                    text: 'Texto'
                    height: dp(50)
                    on_release: root.compartilhar()

<TelaCupom>:
    BoxLayout:
        orientation: 'vertical'
        BarraTopo:
            titulo: 'Cupom de venda'
        ScrollView:
            do_scroll_x: False
            AnchorLayout:
                size_hint_y: None
                height: cupom.height + dp(24)
                anchor_y: 'top'
                padding: dp(12)
                BoxLayout:
                    id: cupom
                    orientation: 'vertical'
                    size_hint: None, None
                    width: min(self.parent.width - dp(24), dp(380))
                    height: self.minimum_height
                    padding: dp(16)
                    spacing: dp(2)
                    canvas.before:
                        Color:
                            rgba: 1, 1, 1, 1
                        Rectangle:
                            pos: self.pos
                            size: self.size
        BoxLayout:
            size_hint_y: None
            height: dp(92)
            padding: dp(8), dp(2), dp(8), dp(8)
            spacing: dp(2)
            orientation: 'vertical'
            canvas.before:
                Color:
                    rgba: hx('#FFFFFF')
                Rectangle:
                    pos: self.pos
                    size: self.size
            Label:
                text: 'Enviar como:'
                font_size: '13sp'
                color: hx('#757575')
                size_hint_y: None
                height: dp(26)
                text_size: self.size
                halign: 'left'
                valign: 'middle'
            BoxLayout:
                spacing: dp(8)
                Botao:
                    text: 'PDF'
                    on_release: root.compartilhar_pdf()
                BotaoSec:
                    text: 'Imagem'
                    height: dp(50)
                    on_release: root.compartilhar_imagem()
                BotaoSec:
                    text: 'Texto'
                    height: dp(50)
                    on_release: root.compartilhar_texto()

<Amostra@Button>:
    background_normal: ''
    size_hint_y: None
    height: dp(44)

<TelaConfig>:
    BoxLayout:
        orientation: 'vertical'
        BarraTopo:
            titulo: 'Configurações'
        ScrollView:
            Coluna:
                Titulo:
                    text: 'Seu negócio (aparece no cupom)'
                Rotulo:
                    text: 'Nome da loja / marca'
                Campo:
                    id: negocio
                Rotulo:
                    text: 'Seu nome'
                Campo:
                    id: vendedor
                Rotulo:
                    text: 'Telefone / WhatsApp'
                Campo:
                    id: telefone
                    input_type: 'tel'
                Rotulo:
                    text: 'Endereço ou Instagram'
                Campo:
                    id: endereco
                Rotulo:
                    text: 'Chave Pix'
                Campo:
                    id: pix
                Rotulo:
                    text: 'Mensagem no fim do cupom'
                Campo:
                    id: rodape
                Titulo:
                    text: 'Logo'
                BoxLayout:
                    size_hint_y: None
                    height: dp(110)
                    spacing: dp(10)
                    canvas.before:
                        Color:
                            rgba: 1, 1, 1, 1
                        Rectangle:
                            pos: self.pos
                            size: self.size
                    Image:
                        source: app.logo
                        opacity: 1 if app.logo else 0
                        fit_mode: 'contain'
                    Label:
                        text: '' if app.logo else 'Sem logo'
                        color: hx('#9E9E9E')
                        size_hint_x: None
                        width: 0 if app.logo else dp(120)
                BoxLayout:
                    size_hint_y: None
                    height: dp(46)
                    spacing: dp(8)
                    BotaoSec:
                        text: 'Escolher logo'
                        on_release: app.escolher_logo()
                    BotaoPerigo:
                        text: 'Remover'
                        size_hint_x: .5
                        on_release: app.remover_logo()
                Titulo:
                    text: 'Cor do aplicativo'
                GridLayout:
                    id: cores
                    cols: 6
                    spacing: dp(6)
                    size_hint_y: None
                    height: self.minimum_height
                Titulo:
                    text: 'Listas'
                Rotulo:
                    text: 'Categorias de produtos (separe por vírgula)'
                CampoTexto:
                    id: categorias
                    height: dp(70)
                Rotulo:
                    text: 'Meios de pagamento (separe por vírgula)'
                CampoTexto:
                    id: meios
                    height: dp(70)
                Widget:
                    size_hint_y: None
                    height: dp(4)
                Botao:
                    text: 'Salvar configurações'
                    on_release: root.salvar()
                Titulo:
                    text: 'Cópia de segurança'
                Rotulo:
                    text: 'Faça backup com frequência e guarde no Google Drive, e-mail ou WhatsApp. Para trocar de celular, restaure o arquivo no aparelho novo.'
                    font_size: '13sp'
                BotaoSec:
                    text: 'Fazer backup agora'
                    on_release: app.fazer_backup()
                BotaoSec:
                    text: 'Restaurar backup'
                    on_release: app.restaurar_backup()
                Rotulo:
                    text: 'Caderneta de Vendas · versão ' + app.versao
                    font_size: '12sp'
                    halign: 'center'
                    color: hx('#9E9E9E')
"""

Builder.load_string(KV)


# ================================================================ widgets


class BarraTopo(BoxLayout):
    titulo = StringProperty("")


class Linha(ButtonBehavior, BoxLayout):
    titulo = StringProperty("")
    sub = StringProperty("")
    direita = StringProperty("")
    direita2 = StringProperty("")
    cor_dir = StringProperty("#212121")
    faixa = BooleanProperty(False)
    acao = StringProperty("")
    chave = NumericProperty(0)

    def on_release(self):
        App.get_running_app().acao_linha(self.acao, int(self.chave))


class CardValor(ButtonBehavior, BoxLayout):
    titulo = StringProperty("")
    valor = StringProperty("R$ 0,00")
    detalhe = StringProperty("")
    cor_valor = StringProperty("#212121")


class LinhaItem(BoxLayout):
    texto = StringProperty("")
    valor = StringProperty("")
    callback = ObjectProperty(None, allownone=True)

    def remover(self):
        if self.callback:
            self.callback(self)


def dados_parcela(p, rotulo):
    """Dicionário para uma Linha de parcela."""
    falta = p["valor_c"] - p["pago_c"]
    h = hoje()
    if falta <= 0:
        cor, st = VERDE, "pago " + data_br(p["data_pag"])
    elif p["vencimento"] < h:
        dias = (date.today() - date.fromisoformat(p["vencimento"])).days
        cor, st = VERMELHO, f"atrasada {dias} dia{'s' if dias > 1 else ''}"
    elif p["vencimento"] == h:
        cor, st = LARANJA, "vence hoje"
    else:
        cor, st = CINZA, "vence " + data_br(p["vencimento"])
    if 0 < p["pago_c"] < p["valor_c"]:
        st = f"falta {fmt(falta)} · " + st
    return {
        "titulo": p["cliente"],
        "sub": f"Parcela {rotulo} · venc. {data_br(p['vencimento'])}",
        "direita": fmt(p["valor_c"]),
        "direita2": st,
        "cor_dir": cor,
        "faixa": True,
        "acao": "parcela",
        "chave": p["id"],
    }


def rotulo_parc(p, forma=None):
    if p["numero"] == 0:
        return "à vista" if forma == "avista" else "entrada"
    return f"{p['numero']}/{p['n_parcelas']}"


def nova_linha(**kw):
    ln = Linha()
    for k, v in kw.items():
        setattr(ln, k, v)
    return ln


# ================================================================ telas


class Tela(Screen):
    def abrir(self, **kw):
        pass

    def atualizar(self, *a):
        pass


class TelaInicio(Tela):
    def atualizar(self, *a):
        b = App.get_running_app().db
        r = b.resumo_geral()
        self.ids.c_receber.valor = fmt(r["aberto_c"])
        self.ids.c_receber.detalhe = f"{r['clientes_devendo']} cliente(s)"
        self.ids.c_atraso.valor = fmt(r["atrasado_c"])
        self.ids.c_atraso.detalhe = f"{r['clientes_atraso']} cliente(s)"
        self.ids.c_vendas.valor = fmt(r["vendas_mes_c"])
        self.ids.c_vendas.detalhe = f"{r['vendas_mes_n']} venda(s)"
        self.ids.c_recebido.valor = fmt(r["recebido_mes_c"])
        self.ids.c_recebido.detalhe = date.today().strftime("%m/%Y")
        box = self.ids.lista_venc
        box.clear_widgets()
        ps = b.parcelas("atrasadas") + b.parcelas("semana")
        if not ps:
            box.add_widget(Factory_rotulo("Nenhuma parcela atrasada ou vencendo "
                                          "nos próximos 7 dias."))
        for p in ps[:10]:
            box.add_widget(nova_linha(**dados_parcela(p, rotulo_parc(p))))
        if len(ps) > 10:
            bt = Factory_botao_sec(f"Ver todas ({len(ps)})")
            bt.bind(on_release=lambda *_: App.get_running_app().ir(
                "parcelas", filtro="abertas"))
            box.add_widget(bt)


def Factory_rotulo(txt, **kw):
    from kivy.factory import Factory
    r = Factory.Rotulo(text=txt, **kw)
    r.padding = (dp(4), dp(8))
    return r


def Factory_botao_sec(txt):
    from kivy.factory import Factory
    return Factory.BotaoSec(text=txt)


class TelaClientes(Tela):
    def abrir(self, **kw):
        self.atualizar()

    def atualizar(self, *a):
        b = App.get_running_app().db
        cs = b.clientes(self.ids.busca.text)
        dados = []
        total = 0
        for c in cs:
            total += max(0, c["saldo_c"])
            if c["saldo_c"] > 0:
                cor = VERMELHO if c["atrasadas"] else "#212121"
                d2 = f"{c['atrasadas']} atrasada(s)" if c["atrasadas"] else "em dia"
            else:
                cor, d2 = VERDE, "sem débito"
            dados.append({"titulo": c["nome"],
                          "sub": c["telefone"] or "sem telefone",
                          "direita": fmt(c["saldo_c"]) if c["saldo_c"] > 0 else "",
                          "direita2": d2, "cor_dir": cor,
                          "faixa": bool(c["atrasadas"]),
                          "acao": "cliente", "chave": c["id"]})
        self.ids.lista.data = dados
        self.ids.resumo.text = (f"{len(cs)} cliente(s) · a receber {fmt(total)}"
                                if cs else "Nenhum cliente. Toque em "
                                "'+ Novo cliente'.")


class TelaClienteForm(Tela):
    cid = NumericProperty(0, allownone=True)
    retorno = StringProperty("")

    def abrir(self, cid=None, retorno="", **kw):
        self.cid = cid or 0
        self.retorno = retorno
        app = App.get_running_app()
        c = app.db.cliente(cid) if cid else None
        for k in ("nome", "telefone", "endereco", "obs"):
            self.ids[k].text = c[k] if c else ""

    def salvar(self):
        app = App.get_running_app()
        try:
            cid = app.db.salvar_cliente(
                self.ids.nome.text, self.ids.telefone.text,
                self.ids.endereco.text, self.ids.obs.text, self.cid or None)
        except ValueError as e:
            app.aviso(str(e))
            return
        app.aviso("Cliente salvo.")
        if self.retorno == "nova_venda":
            app.voltar()
            app.sm.get_screen("nova_venda").definir_cliente(cid)
        elif self.cid:
            app.voltar()
        else:
            app.voltar()
            app.ir("cliente", cid=cid)

    def excluir(self):
        app = App.get_running_app()

        def ok():
            try:
                app.db.excluir_cliente(self.cid)
            except ValueError as e:
                app.aviso(str(e))
                return
            app.aviso("Cliente excluído.")
            app.voltar_para("clientes")
        app.confirmar("Excluir este cliente?", ok)


class TelaCliente(Tela):
    cid = NumericProperty(0)
    nome = StringProperty("")

    def abrir(self, cid=None, **kw):
        if cid:
            self.cid = cid
        self.atualizar()

    def atualizar(self, *a):
        app = App.get_running_app()
        b = app.db
        c = b.cliente(self.cid)
        if c is None:
            return
        self.nome = c["nome"]
        info = []
        if c["telefone"]:
            info.append(f"Tel.: {c['telefone']}")
        if c["endereco"]:
            info.append(c["endereco"])
        if c["obs"]:
            info.append(f"[i]{c['obs']}[/i]")
        info.append("Saldo devedor:")
        self.ids.info.text = "\n".join(info)
        s = b.saldo_cliente(self.cid)
        cor = VERMELHO if s > 0 else VERDE
        self.ids.saldo.text = f"[color={cor}]{fmt(s)}[/color]"
        ab = self.ids.abertas
        ab.clear_widgets()
        ps = b.parcelas("abertas", cliente_id=self.cid)
        for p in ps:
            v = b.venda(p["venda_id"])
            d = dados_parcela(p, rotulo_parc(p, v["forma"]))
            d["titulo"] = f"Venda nº {p['venda_id']} de {data_br(p['data_venda'])}"
            ab.add_widget(nova_linha(**d))
        if not ps:
            ab.add_widget(Factory_rotulo("Nenhuma parcela em aberto."))
        cp = self.ids.compras
        cp.clear_widgets()
        vs = b.vendas(cliente_id=self.cid)
        for v in vs:
            falta = v["total_c"] - v["pago_c"]
            cp.add_widget(nova_linha(
                titulo=f"Venda nº {v['id']} · {data_br(v['data'])}",
                sub=("À vista" if v["forma"] == "avista"
                     else f"Parcelado {v['n_parcelas']}x"),
                direita=fmt(v["total_c"]),
                direita2="quitada" if falta <= 0 else f"falta {fmt(falta)}",
                cor_dir=VERDE if falta <= 0 else CINZA,
                acao="venda", chave=v["id"]))
        if not vs:
            cp.add_widget(Factory_rotulo("Nenhuma compra registrada."))

    def cobrar(self):
        app = App.get_running_app()
        c = app.db.cliente(self.cid)
        if app.db.saldo_cliente(self.cid) <= 0:
            app.aviso("Este cliente não tem débito.")
            return
        app.whatsapp(c["telefone"], db.texto_cobranca(app.db, self.cid))


class TelaNovaVenda(Tela):
    cid = NumericProperty(0)
    cliente_nome = StringProperty("")
    parcelado = BooleanProperty(False)
    txt_total = StringProperty("")

    def on_kv_post(self, *a):
        self.itens = []
        self.vencs = []
        # o bloco de parcelas só entra na tela quando "Parcelado" está marcado
        self._card = self.ids.card_parc.__self__
        self._card.parent.remove_widget(self._card)

    def on_parcelado(self, *a):
        if not hasattr(self, "_card"):
            return
        caixa = self.ids.caixa_parc
        if self.parcelado and self._card.parent is None:
            caixa.add_widget(self._card)
        elif not self.parcelado and self._card.parent is not None:
            caixa.remove_widget(self._card)
        self.recalcular()

    def regerar_vencs(self, *a):
        """Recalcula as datas mensais a partir do 1º vencimento."""
        self.vencs = []
        self.recalcular()

    def mudar_venc(self, i):
        app = App.get_running_app()

        def ok(d):
            if i < len(self.vencs):
                self.vencs[i] = d.isoformat()
                self.vencs_editados = True
                self.recalcular()
        app.escolher_data(self.vencs[i], ok,
                          titulo=f"Vencimento da parcela {i + 1}")

    def abrir(self, cid=None, **kw):
        app = App.get_running_app()
        self.itens = []
        self.ids.itens.clear_widgets()
        self.cid = 0
        self.cliente_nome = ""
        if cid:
            self.definir_cliente(cid)
        self.ids.data.text = data_br(hoje())
        self.ids.desc.text = ""
        self.ids.qtd.text = "1"
        self.ids.unit.text = ""
        self.ids.desconto.text = ""
        self.ids.entrada.text = ""
        self.ids.obs.text = ""
        self.ids.nparc.text = "2"
        cats = app.db.lista_cfg("categorias")
        self.ids.cat.values = cats
        self.ids.cat.text = cats[0] if cats else ""
        meios = app.db.lista_cfg("meios")
        self.ids.meio.values = meios
        self.ids.meio.text = meios[0] if meios else ""
        self.ids.venc.text = data_br(db.somar_meses(date.today(), 1).isoformat())
        self.vencs = []
        self.ids.ab_avista.state = "down"
        self.parcelado = False
        self.ids.rolagem.scroll_y = 1
        self.recalcular()

    def definir_cliente(self, cid):
        c = App.get_running_app().db.cliente(cid)
        if c:
            self.cid = cid
            self.cliente_nome = c["nome"]

    def escolher_cliente(self):
        App.get_running_app().escolher_cliente(self.definir_cliente,
                                               novo_retorno="nova_venda")

    def add_item(self):
        app = App.get_running_app()
        desc = self.ids.desc.text.strip()
        try:
            unit = reais_para_centavos(self.ids.unit.text)
        except ValueError:
            app.aviso("Informe o valor unitário.")
            return
        try:
            q = float((self.ids.qtd.text or "1").replace(",", "."))
            if q <= 0:
                raise ValueError
        except ValueError:
            app.aviso("Quantidade inválida.")
            return
        cat = self.ids.cat.text if self.ids.cat.text != "Categoria" else ""
        it = {"descricao": desc or cat or "Produto", "categoria": cat,
              "qtd": q, "unit_c": unit}
        self.itens.append(it)
        w = LinhaItem(texto=(f"{q:g} x {it['descricao']}"
                             f"\n[size=12sp][color=#757575]{cat} · "
                             f"{fmt(unit)} cada[/color][/size]"),
                      valor=fmt(round(q * unit)), callback=self.remover_item)
        w.item = it
        self.ids.itens.add_widget(w)
        self.ids.desc.text = ""
        self.ids.qtd.text = "1"
        self.ids.unit.text = ""
        self.recalcular()

    def remover_item(self, w):
        self.itens.remove(w.item)
        self.ids.itens.remove_widget(w)
        self.recalcular()

    def _valores(self):
        sub = sum(round(i["qtd"] * i["unit_c"]) for i in self.itens)
        try:
            desc = reais_para_centavos(self.ids.desconto.text) \
                if self.ids.desconto.text.strip() else 0
        except ValueError:
            desc = 0
        return sub, desc, max(0, sub - desc)

    def recalcular(self, *a):
        if not hasattr(self, "itens"):
            return
        sub, desc, tot = self._valores()
        self.txt_total = (f"[size=13sp]Subtotal {fmt(sub)}[/size]\n"
                          f"[b][size=20sp]Total {fmt(tot)}[/size][/b]")
        if not self.parcelado:
            return
        try:
            ent = reais_para_centavos(self.ids.entrada.text) \
                if self.ids.entrada.text.strip() else 0
        except ValueError:
            ent = 0
        try:
            n = int(self.ids.nparc.text)
        except ValueError:
            n = 1
        if tot <= 0:
            self.ids.previa.text = "Adicione produtos para ver as parcelas."
            return
        if ent >= tot:
            self.ids.previa.text = ("[color=#C62828]A entrada deve ser menor "
                                    "que o total.[/color]")
            return
        try:
            pv = date.fromisoformat(data_iso(self.ids.venc.text))
        except ValueError:
            self.ids.previa.text = "[color=#C62828]Data de vencimento inválida.[/color]"
            return
        vals = db.dividir_parcelas(tot - ent, n)
        if len(self.vencs) != n:
            self.vencs = [db.somar_meses(pv, i).isoformat() for i in range(n)]
        txt = "[b]Parcelas[/b] (toque numa data para mudar o vencimento)"
        if ent:
            txt += f"\nEntrada hoje: {fmt(ent)}"
        self.ids.previa.text = txt
        from kivy.factory import Factory
        lista = self.ids.lista_parc
        lista.clear_widgets()
        for i, v in enumerate(vals):
            bt = Factory.CampoData(
                text=f"{i + 1}/{n}   {data_br(self.vencs[i])}   {fmt(v)}",
                font_size=sp(16))
            bt.fbind("on_release", lambda *_, i=i: self.mudar_venc(i))
            bt.escolha_manual = True
            lista.add_widget(bt)

    def salvar(self):
        app = App.get_running_app()
        if self.ids.unit.text.strip():
            self.add_item()   # item digitado e não adicionado
        if not self.cid:
            app.aviso("Escolha o cliente.")
            return
        if not self.itens:
            app.aviso("Adicione pelo menos um produto.")
            return
        try:
            d = data_iso(self.ids.data.text)
        except ValueError:
            app.aviso("Data da venda inválida (use dd/mm/aaaa).")
            return
        sub, desc, tot = self._valores()
        kw = dict(cliente_id=self.cid, data=d, itens=self.itens,
                  desconto_c=desc, meio=self.ids.meio.text,
                  obs=self.ids.obs.text.strip())
        try:
            if self.parcelado:
                ent = reais_para_centavos(self.ids.entrada.text) \
                    if self.ids.entrada.text.strip() else 0
                n = int(self.ids.nparc.text)
                if len(self.vencs) != n:
                    self.regerar_vencs()
                kw.update(forma="parcelado", entrada_c=ent, n_parcelas=n,
                          primeiro_venc=data_iso(self.ids.venc.text),
                          vencimentos=list(self.vencs) or None)
            else:
                kw.update(forma="avista")
            vid = app.db.registrar_venda(**kw)
        except ValueError as e:
            app.aviso(str(e))
            return
        app.aviso("Venda registrada!")
        app.substituir("venda", vid=vid)


class TelaVenda(Tela):
    vid = NumericProperty(0)
    cid = NumericProperty(0)

    def abrir(self, vid=None, **kw):
        if vid:
            self.vid = vid
        self.atualizar()

    def atualizar(self, *a):
        b = App.get_running_app().db
        v = b.venda(self.vid)
        if v is None:
            return
        self.cid = v["cliente_id"]
        forma = ("À vista" if v["forma"] == "avista"
                 else f"Parcelado em {v['n_parcelas']}x")
        pago = sum(p["pago_c"] for p in b.parcelas_venda(self.vid))
        falta = v["total_c"] - pago
        info = [f"[b]{v['cliente']}[/b]", f"Data: {data_br(v['data'])}",
                f"{forma}" + (f" · {v['meio']}" if v["meio"] else "")]
        if v["desconto_c"]:
            info.append(f"Subtotal {fmt(v['subtotal_c'])} · desconto "
                        f"{fmt(v['desconto_c'])}")
        info.append(f"[size=20sp][b]Total {fmt(v['total_c'])}[/b][/size]")
        info.append(f"[color={VERDE}]Pago {fmt(pago)}[/color]   "
                    + (f"[color={VERMELHO}]Falta {fmt(falta)}[/color]"
                       if falta > 0 else "[b]Quitada[/b]"))
        if v["obs"]:
            info.append(f"[i]{v['obs']}[/i]")
        self.ids.info.text = "\n".join(info)
        its = []
        for it in b.itens(self.vid):
            its.append(f"{it['qtd']:g} x {it['descricao']}  "
                       f"[color=#757575]({it['categoria']})[/color]   "
                       f"[b]{fmt(it['total_c'])}[/b]")
        self.ids.itens.text = "\n".join(its)
        box = self.ids.parcelas
        box.clear_widgets()
        for p in b.parcelas_venda(self.vid):
            d = dados_parcela(p, rotulo_parc(p, v["forma"]))
            d["titulo"] = ("Pagamento à vista" if v["forma"] == "avista"
                           else ("Entrada" if p["numero"] == 0
                                 else f"Parcela {p['numero']}/{v['n_parcelas']}"))
            d["sub"] = f"Vencimento {data_br(p['vencimento'])}"
            box.add_widget(nova_linha(**d))

    def excluir(self):
        app = App.get_running_app()

        def ok():
            app.db.excluir_venda(self.vid)
            app.aviso("Venda excluída.")
            app.voltar()
        app.confirmar("Excluir esta venda e todas as suas parcelas e "
                      "pagamentos? Isso não pode ser desfeito.", ok)


class TelaParcelas(Tela):
    filtro = StringProperty("atrasadas")

    def abrir(self, filtro=None, **kw):
        if filtro:
            self.filtro = filtro
        for k in ("atrasadas", "semana", "abertas", "pagas"):
            self.ids["f_" + k].state = "down" if k == self.filtro else "normal"
        self.atualizar()

    def mudar(self, f):
        self.filtro = f
        self.atualizar()

    def atualizar(self, *a):
        b = App.get_running_app().db
        ps = b.parcelas(self.filtro)
        if self.filtro == "pagas":
            ps = ps[:300]
        dados = []
        tot = 0
        for p in ps:
            tot += (p["pago_c"] if self.filtro == "pagas"
                    else p["valor_c"] - p["pago_c"])
            dados.append(dados_parcela(p, rotulo_parc(p)))
        self.ids.lista.data = dados
        nomes = {"atrasadas": "em atraso", "semana": "vencendo em 7 dias",
                 "abertas": "em aberto", "pagas": "recebidas (últimas)"}
        cor = VERDE if self.filtro == "pagas" else (
            VERMELHO if self.filtro == "atrasadas" else "#212121")
        self.ids.resumo.text = (f"{len(ps)} parcela(s) {nomes[self.filtro]}: "
                                f"[color={cor}]{fmt(tot)}[/color]")


class TelaVendas(Tela):
    def abrir(self, **kw):
        if not self.ids.d1.text:
            self.periodo("mes")
            self.ids.p_mes.state = "down"
        else:
            self.atualizar()

    def periodo(self, p):
        t = date.today()
        if p == "hoje":
            a = z = t.isoformat()
        elif p == "mes":
            a, z = db.inicio_mes(t), db.fim_mes(t)
        else:
            m = db.somar_meses(t.replace(day=1), -1)
            a, z = db.inicio_mes(m), db.fim_mes(m)
        self.ids.d1.text = data_br(a)
        self.ids.d2.text = data_br(z)
        self.atualizar()

    def atualizar(self, *a):
        app = App.get_running_app()
        try:
            d1 = data_iso(self.ids.d1.text)
            d2 = data_iso(self.ids.d2.text)
        except ValueError:
            app.aviso("Datas inválidas (use dd/mm/aaaa).")
            return
        vs = app.db.vendas(d1, d2)
        tot = 0
        dados = []
        for v in vs:
            tot += v["total_c"]
            falta = v["total_c"] - v["pago_c"]
            dados.append({
                "titulo": v["cliente"],
                "sub": f"nº {v['id']} · {data_br(v['data'])} · "
                       + ("à vista" if v["forma"] == "avista"
                          else f"{v['n_parcelas']}x"),
                "direita": fmt(v["total_c"]),
                "direita2": "quitada" if falta <= 0 else f"falta {fmt(falta)}",
                "cor_dir": VERDE if falta <= 0 else CINZA,
                "faixa": False, "acao": "venda", "chave": v["id"]})
        self.ids.lista.data = dados
        self.ids.resumo.text = f"{len(vs)} venda(s) · total [b]{fmt(tot)}[/b]"


class TelaRelatorios(Tela):
    def abrir(self, **kw):
        if not self.ids.d1.text:
            self.ids.d1.text = data_br(db.inicio_mes())
            self.ids.d2.text = data_br(db.fim_mes())

    def _periodo(self):
        try:
            return data_iso(self.ids.d1.text), data_iso(self.ids.d2.text)
        except ValueError:
            App.get_running_app().aviso("Datas inválidas (use dd/mm/aaaa).")
            return None

    def periodo(self, tipo):
        p = self._periodo()
        if p:
            App.get_running_app().ir("relatorio", tipo=tipo, d1=p[0], d2=p[1])

    def por_cliente(self):
        app = App.get_running_app()
        app.escolher_cliente(lambda cid: app.ir("relatorio", tipo="cliente",
                                                cid=cid))

    def planilha(self, tipo):
        app = App.get_running_app()
        if tipo == "vendas":
            p = self._periodo()
            if not p:
                return
            txt = db.csv_vendas(app.db, *p)
            nome = f"vendas_{p[0]}_a_{p[1]}.csv"
        elif tipo == "parcelas":
            txt, nome = db.csv_parcelas(app.db), f"parcelas_{hoje()}.csv"
        else:
            txt, nome = db.csv_clientes(app.db), f"clientes_{hoje()}.csv"
        caminho = os.path.join(app.pasta_saida(), nome)
        with open(caminho, "w", encoding="utf-8", newline="") as f:
            f.write(txt)
        app.compartilhar_arquivo(caminho)


class TelaRelatorio(Tela):
    def abrir(self, tipo="geral", cid=None, d1=None, d2=None, **kw):
        b = App.get_running_app().db
        d1 = d1 or db.inicio_mes()
        d2 = d2 or db.fim_mes()
        self.tipo = tipo
        self.params = (tipo, cid, d1, d2)
        txt = self.gerar(40)
        cab = b.cfg("negocio")
        self.texto = cab + "\n" + txt
        self.ids.txt.text = self.texto

    def gerar(self, larg):
        b = App.get_running_app().db
        tipo, cid, d1, d2 = self.params
        if tipo == "cliente":
            return db.relatorio_cliente(b, cid, larg)
        if tipo == "vendas":
            return db.relatorio_vendas(b, d1, d2, larg)
        if tipo == "recebimentos":
            return db.relatorio_recebimentos(b, d1, d2, larg)
        if tipo == "aberto":
            return db.relatorio_aberto(b, larg)
        return db.relatorio_geral(b, larg)

    def compartilhar(self):
        App.get_running_app().compartilhar_texto(self.texto)

    def pdf(self):
        import documentos
        app = App.get_running_app()
        nomes = {"geral": "geral", "aberto": "contas_a_receber",
                 "vendas": "vendas", "recebimentos": "recebimentos",
                 "cliente": "extrato"}
        nome = f"relatorio_{nomes.get(self.tipo, self.tipo)}_{hoje()}"
        if self.tipo == "cliente":
            c = app.db.cliente(self.params[1])
            if c:
                nome = "extrato_" + "_".join(c["nome"].split()[:2])
        caminho = os.path.join(app.pasta_saida(), app.nome_arquivo(nome) + ".pdf")
        try:
            documentos.relatorio_pdf(app.db, self.gerar(72), caminho,
                                     app.logo_px(), titulo=nome)
        except Exception as e:
            app.aviso(f"Erro ao gerar o PDF: {e}")
            return
        app.compartilhar_arquivo(caminho)

    def imagem(self):
        app = App.get_running_app()
        caminho = os.path.join(app.pasta_saida(),
                               f"relatorio_{self.tipo}_{int(time.time())}.png")
        self.ids.txt.parent.export_to_png(caminho, scale=2)
        app.compartilhar_arquivo(caminho)


class TelaCupom(Tela):
    vid = NumericProperty(0)

    def abrir(self, vid=None, **kw):
        if vid:
            self.vid = vid
        Clock.schedule_once(lambda dt: self.montar(), 0)

    def _lbl(self, txt, tam=14, neg=False, al="left", cor="#212121"):
        lb = Label(text=txt, font_size=sp(tam), bold=neg, color=get_color_from_hex(cor),
                   size_hint_y=None, halign=al, markup=True)
        lb.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
                texture_size=lambda w, v: setattr(w, "height", v[1] + dp(2)))
        return lb

    def _par(self, esq, dir_, tam=14, neg=False, cor="#212121"):
        bx = BoxLayout(size_hint_y=None, spacing=dp(6))
        a = self._lbl(esq, tam, neg, "left", cor)
        b_ = self._lbl(dir_, tam, neg, "right", cor)
        b_.size_hint_x = None
        b_.width = dp(120)
        bx.add_widget(a)
        bx.add_widget(b_)
        a.bind(height=lambda w, v: setattr(bx, "height", max(v, b_.height)))
        b_.bind(height=lambda w, v: setattr(bx, "height", max(v, a.height)))
        return bx

    def _sep(self):
        from kivy.uix.widget import Widget
        from kivy.graphics import Color, Line
        w = Widget(size_hint_y=None, height=dp(14))
        with w.canvas:
            Color(.6, .6, .6, 1)
            ln = Line(points=[0, 0, 0, 0], width=1, dash_length=4,
                      dash_offset=3)

        def upd(*a):
            ln.points = [w.x, w.center_y, w.right, w.center_y]
        w.bind(pos=upd, size=upd)
        return w

    def montar(self):
        from kivy.uix.image import Image
        app = App.get_running_app()
        b = app.db
        v = b.venda(self.vid)
        cx = self.ids.cupom
        cx.clear_widgets()
        if v is None:
            return
        if app.logo:
            cx.add_widget(Image(source=app.logo, size_hint_y=None,
                                height=dp(90), fit_mode="contain"))
        cx.add_widget(self._lbl(b.cfg("negocio"), 20, True, "center",
                                b.cfg("cor") or "#212121"))
        for k in ("vendedor", "telefone", "endereco"):
            if b.cfg(k):
                cx.add_widget(self._lbl(b.cfg(k), 13, False, "center", "#616161"))
        cx.add_widget(self._sep())
        cx.add_widget(self._lbl(f"CUPOM DE VENDA Nº {self.vid:05d}", 15, True,
                                "center"))
        cx.add_widget(self._lbl(f"Data: {data_br(v['data'])}", 13, al="center"))
        cx.add_widget(self._lbl(f"Cliente: [b]{v['cliente']}[/b]", 14))
        cx.add_widget(self._sep())
        for it in b.itens(self.vid):
            cx.add_widget(self._par(
                f"{it['descricao']}\n[size=12sp][color=#757575]"
                f"{it['qtd']:g} x {fmt(it['unit_c'])}[/color][/size]",
                fmt(it["total_c"])))
        cx.add_widget(self._sep())
        if v["desconto_c"]:
            cx.add_widget(self._par("Subtotal", fmt(v["subtotal_c"]), 13))
            cx.add_widget(self._par("Desconto", "-" + fmt(v["desconto_c"]), 13))
        cx.add_widget(self._par("TOTAL", fmt(v["total_c"]), 18, True))
        if v["forma"] == "avista":
            cx.add_widget(self._lbl("Pagamento à vista"
                                    + (f" · {v['meio']}" if v["meio"] else ""),
                                    13))
        else:
            cx.add_widget(self._lbl(f"Parcelado em {v['n_parcelas']}x", 14, True))
            for p in b.parcelas_venda(self.vid):
                rot = ("Entrada" if p["numero"] == 0
                       else f"{p['numero']}/{v['n_parcelas']}")
                pago = p["pago_c"] >= p["valor_c"]
                cx.add_widget(self._par(
                    f"{rot}  venc. {data_br(p['vencimento'])}",
                    fmt(p["valor_c"]) + (" (pago)" if pago else ""), 13,
                    cor=VERDE if pago else "#212121"))
        if b.cfg("pix"):
            cx.add_widget(self._sep())
            cx.add_widget(self._lbl(f"Pix: [b]{b.cfg('pix')}[/b]", 13, al="center"))
        if b.cfg("rodape"):
            cx.add_widget(self._sep())
            cx.add_widget(self._lbl(b.cfg("rodape"), 14, al="center"))
        cx.add_widget(self._lbl(f"Emitido em {data_br(hoje())}", 11, al="center",
                                cor="#9E9E9E"))

    def compartilhar_imagem(self):
        app = App.get_running_app()
        caminho = os.path.join(app.pasta_saida(), f"cupom_{self.vid:05d}.png")
        self.ids.cupom.export_to_png(caminho, scale=2)
        app.compartilhar_arquivo(caminho)

    def compartilhar_pdf(self):
        import documentos
        app = App.get_running_app()
        v = app.db.venda(self.vid)
        nome = app.nome_arquivo(f"cupom_{self.vid:05d}_"
                                + "_".join(v["cliente"].split()[:2]))
        caminho = os.path.join(app.pasta_saida(), nome + ".pdf")
        try:
            documentos.cupom_pdf(app.db, self.vid, caminho, app.logo_px())
        except Exception as e:
            app.aviso(f"Erro ao gerar o PDF: {e}")
            return
        app.compartilhar_arquivo(caminho)

    def compartilhar_texto(self):
        app = App.get_running_app()
        v = app.db.venda(self.vid)
        app.whatsapp(v["telefone"], db.texto_cupom(app.db, self.vid))


class TelaConfig(Tela):
    def abrir(self, **kw):
        b = App.get_running_app().db
        for k in ("negocio", "vendedor", "telefone", "endereco", "pix", "rodape"):
            self.ids[k].text = b.cfg(k)
        self.ids.categorias.text = ", ".join(b.lista_cfg("categorias"))
        self.ids.meios.text = ", ".join(b.lista_cfg("meios"))
        g = self.ids.cores
        g.clear_widgets()
        from kivy.factory import Factory
        atual = b.cfg("cor")
        for c in CORES:
            bt = Factory.Amostra(background_color=get_color_from_hex(c),
                                 text="OK" if c.lower() == atual.lower() else "",
                                 font_name="Roboto", bold=True)
            bt.bind(on_release=lambda w, c=c: self.escolher_cor(c))
            g.add_widget(bt)

    def escolher_cor(self, c):
        app = App.get_running_app()
        app.db.set_cfg("cor", c)
        app.aplicar_cor(c)
        for bt, cc in zip(self.ids.cores.children[::-1], CORES):
            bt.text = "OK" if cc == c else ""

    def salvar(self):
        app = App.get_running_app()
        b = app.db
        if not self.ids.negocio.text.strip():
            app.aviso("Informe o nome da loja.")
            return
        for k in ("negocio", "vendedor", "telefone", "endereco", "pix", "rodape"):
            b.set_cfg(k, self.ids[k].text.strip())
        for k in ("categorias", "meios"):
            itens = [x.strip() for x in self.ids[k].text.replace("\n", ",")
                     .split(",") if x.strip()]
            if itens:
                b.set_cfg(k, ",".join(itens))
        app.carregar_identidade()
        app.aviso("Configurações salvas.")
        app.voltar()


# ================================================================ app


class Caderneta(App):
    cor = ListProperty(get_color_from_hex("#7B1FA2"))
    cor_escura = ListProperty(get_color_from_hex("#4A148C"))
    logo = StringProperty("")
    negocio = StringProperty("")
    subtitulo = StringProperty("")
    versao = StringProperty("1.3")

    def build(self):
        self.title = "Caderneta de Vendas"
        Window.clearcolor = get_color_from_hex("#F3F1F5")
        Window.softinput_mode = "below_target"
        os.makedirs(self.user_data_dir, exist_ok=True)
        self.caminho_db = os.path.join(self.user_data_dir, "caderneta.db")
        self.db = db.Banco(self.caminho_db)
        self.carregar_identidade()
        self.historico = []
        self.popups = []
        sm = ScreenManager(transition=NoTransition())
        telas = {"inicio": TelaInicio, "clientes": TelaClientes,
                 "cliente_form": TelaClienteForm, "cliente": TelaCliente,
                 "nova_venda": TelaNovaVenda, "venda": TelaVenda,
                 "parcelas": TelaParcelas, "vendas": TelaVendas,
                 "relatorios": TelaRelatorios, "relatorio": TelaRelatorio,
                 "cupom": TelaCupom, "config": TelaConfig}
        for nome, cls in telas.items():
            sm.add_widget(cls(name=nome))
        self.sm = sm
        Window.bind(on_keyboard=self.tecla)
        Clock.schedule_once(lambda dt: sm.get_screen("inicio").atualizar(), 0)
        if ANDROID:
            Clock.schedule_once(self.permissoes, 1)
        return sm

    def permissoes(self, *a):
        try:
            from android import api_version
            if api_version < 29:
                from android.permissions import Permission, request_permissions
                request_permissions([Permission.WRITE_EXTERNAL_STORAGE,
                                     Permission.READ_EXTERNAL_STORAGE])
        except Exception as e:
            print("permissões:", e)

    def on_resume(self):
        tela = self.sm.current_screen
        Clock.schedule_once(lambda dt: tela.atualizar(), .2)

    def on_pause(self):
        return True

    # --------------------------------------------------- identidade/tema
    def carregar_identidade(self):
        b = self.db
        self.aplicar_cor(b.cfg("cor"))
        lg = b.cfg("logo")
        self.logo = lg if lg and os.path.exists(lg) else ""
        self.negocio = b.cfg("negocio")
        partes = [b.cfg("vendedor"), b.cfg("telefone")]
        self.subtitulo = " · ".join(p for p in partes if p) or \
            "Toque em Configurações para personalizar"

    def aplicar_cor(self, hexa):
        try:
            c = get_color_from_hex(hexa)
        except Exception:
            c = get_color_from_hex("#7B1FA2")
        self.cor = c
        self.cor_escura = [c[0] * .7, c[1] * .7, c[2] * .7, 1]
        if ANDROID:
            self._barra_status(hexa)

    @mainthread
    def _barra_status(self, hexa):
        try:
            from android.runnable import run_on_ui_thread
            from jnius import autoclass
            Color = autoclass("android.graphics.Color")
            act = autoclass("org.kivy.android.PythonActivity").mActivity

            @run_on_ui_thread
            def f():
                w = act.getWindow()
                w.setStatusBarColor(Color.parseColor(hexa))
            f()
        except Exception as e:
            print("status bar:", e)

    # --------------------------------------------------- navegação
    def ir(self, nome, **kw):
        if self.sm.current != nome:
            self.historico.append((self.sm.current,
                                   getattr(self, "_kw_atual", {})))
        self._kw_atual = kw
        tela = self.sm.get_screen(nome)
        tela.abrir(**kw)
        self.sm.current = nome

    def substituir(self, nome, **kw):
        """Troca a tela atual sem empilhar (ex.: nova venda -> venda)."""
        self._kw_atual = kw
        tela = self.sm.get_screen(nome)
        tela.abrir(**kw)
        self.sm.current = nome

    def voltar(self):
        if not self.historico:
            self.sm.current = "inicio"
            self.sm.get_screen("inicio").atualizar()
            return False
        nome, kw = self.historico.pop()
        self._kw_atual = kw
        self.sm.current = nome
        tela = self.sm.current_screen
        if nome in ("nova_venda", "cliente_form", "config", "relatorios"):
            pass   # preserva o que foi digitado
        elif nome == "relatorio":
            tela.abrir(**kw)
        else:
            tela.atualizar()
        return True

    def voltar_para(self, nome):
        while self.historico and self.historico[-1][0] != nome:
            self.historico.pop()
        self.voltar()

    def tecla(self, window, key, *a):
        if key == 27:   # botão voltar do Android / Esc
            if self.popups:
                self.popups[-1].dismiss()
                return True
            if self.sm.current == "inicio":
                return False
            self.voltar()
            return True
        return False

    def acao_linha(self, acao, chave):
        if acao == "cliente":
            self.ir("cliente", cid=chave)
        elif acao == "venda":
            self.ir("venda", vid=chave)
        elif acao == "parcela":
            self.popup_parcela(chave)

    # --------------------------------------------------- popups
    def _popup(self, titulo, conteudo, altura=None):
        from kivy.uix.modalview import ModalView
        from kivy.graphics import Color, RoundedRectangle
        p = ModalView(size_hint=(.94, None),
                      height=min(altura or dp(420), Window.height * .92),
                      background="", background_color=(0, 0, 0, 0),
                      overlay_color=(0, 0, 0, .55))
        caixa = BoxLayout(orientation="vertical")
        with caixa.canvas.before:
            Color(.98, .98, .98, 1)
            fundo = RoundedRectangle(radius=[dp(12)])
            cor_barra = Color(*self.cor)
            barra = RoundedRectangle(radius=[dp(12), dp(12), 0, 0])

        def upd(*a):
            fundo.pos, fundo.size = caixa.pos, caixa.size
            barra.pos = (caixa.x, caixa.top - dp(50))
            barra.size = (caixa.width, dp(50))
        caixa.bind(pos=upd, size=upd)
        tit = Label(text=titulo, color=(1, 1, 1, 1), bold=True,
                    font_size=sp(17), size_hint_y=None, height=dp(50),
                    halign="left", valign="middle", padding=(dp(16), 0))
        tit.bind(size=lambda w, v: setattr(w, "text_size", v))
        caixa.add_widget(tit)
        caixa.add_widget(conteudo)
        p.add_widget(caixa)
        p.bind(on_dismiss=lambda *_: self.popups.remove(p)
               if p in self.popups else None)
        self.popups.append(p)
        return p

    def aviso(self, msg):
        lb = Label(text=msg, color=(1, 1, 1, 1), font_size=sp(15),
                   size_hint=(None, None), halign="center",
                   padding=(dp(16), dp(10)))
        lb.text_size = (Window.width * .8, None)
        lb.texture_update()
        lb.size = lb.texture_size
        lb.pos = ((Window.width - lb.width) / 2, dp(90))
        from kivy.graphics import Color, RoundedRectangle
        with lb.canvas.before:
            Color(.13, .13, .13, .92)
            RoundedRectangle(pos=lb.pos, size=lb.size, radius=[dp(18)])
        Window.add_widget(lb)
        Clock.schedule_once(lambda dt: Window.remove_widget(lb), 2.6)

    def confirmar(self, msg, ao_confirmar, texto_ok="Sim, confirmar"):
        from kivy.factory import Factory
        bx = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(12))
        lb = Factory.Rotulo(text=msg, font_size=sp(16))
        bx.add_widget(lb)
        bx.add_widget(BoxLayout())
        linha = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))
        b1 = Factory.BotaoSec(text="Cancelar")
        b2 = Factory.Botao(text=texto_ok)
        linha.add_widget(b1)
        linha.add_widget(b2)
        bx.add_widget(linha)
        p = self._popup("Confirmação", bx, dp(260))
        b1.bind(on_release=lambda *_: p.dismiss())
        b2.bind(on_release=lambda *_: (p.dismiss(), ao_confirmar()))
        p.open()

    def escolher_cliente(self, callback, novo_retorno=""):
        from kivy.factory import Factory
        from kivy.uix.scrollview import ScrollView
        from kivy.uix.gridlayout import GridLayout
        bx = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))
        busca = Factory.Campo(hint_text="Buscar cliente")
        bx.add_widget(busca)
        sv = ScrollView()
        grade = GridLayout(cols=1, size_hint_y=None, spacing=dp(1))
        grade.bind(minimum_height=grade.setter("height"))
        sv.add_widget(grade)
        bx.add_widget(sv)
        bt_novo = Factory.Botao(text="+ Cadastrar novo cliente")
        bx.add_widget(bt_novo)
        p = self._popup("Escolha o cliente", bx, Window.height * .82)

        def escolher(cid):
            p.dismiss()
            callback(cid)

        def filtrar(*a):
            grade.clear_widgets()
            for c in self.db.clientes(busca.text)[:200]:
                ln = Linha(titulo=c["nome"], sub=c["telefone"] or "",
                           direita=fmt(c["saldo_c"]) if c["saldo_c"] > 0 else "",
                           cor_dir=VERMELHO if c["atrasadas"] else "#212121")
                ln.bind(on_release=lambda w, cid=c["id"]: escolher(cid))
                grade.add_widget(ln)
            if not grade.children:
                grade.add_widget(Factory_rotulo("Nenhum cliente encontrado."))
        busca.bind(text=filtrar)
        filtrar()

        def novo(*a):
            p.dismiss()
            self.ir("cliente_form", cid=None, retorno=novo_retorno)
        bt_novo.bind(on_release=novo)
        p.open()

    def escolher_data(self, alvo, callback=None, titulo="Escolha a data"):
        """Calendário. alvo: um CampoData (recebe a data escolhida no texto)
        ou uma data ISO inicial. callback(date) é chamado ao confirmar."""
        import calendar as cal
        from kivy.factory import Factory
        from kivy.uix.gridlayout import GridLayout
        campo = None
        if isinstance(alvo, Button):
            if getattr(alvo, "escolha_manual", False):
                return
            campo = alvo
            inicial = alvo.text
        else:
            inicial = alvo or ""
        try:
            sel = date.fromisoformat(data_iso(inicial)) if "/" in inicial \
                else date.fromisoformat(inicial)
        except ValueError:
            sel = date.today()
        estado = {"ano": sel.year, "mes": sel.month, "sel": sel}
        MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
                 "Julho", "Agosto", "Setembro", "Outubro", "Novembro",
                 "Dezembro"]

        bx = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(6))
        topo = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        b_ant = Factory.BotaoSec(text="<", size_hint_x=None, width=dp(56))
        rot = Label(bold=True, font_size=sp(18), color=self.cor)
        b_prox = Factory.BotaoSec(text=">", size_hint_x=None, width=dp(56))
        for w in (b_ant, rot, b_prox):
            topo.add_widget(w)
        bx.add_widget(topo)
        sem = GridLayout(cols=7, size_hint_y=None, height=dp(26))
        for d in ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"):
            sem.add_widget(Label(text=d, font_size=sp(13),
                                 color=get_color_from_hex("#757575")))
        bx.add_widget(sem)
        grade = GridLayout(cols=7, spacing=dp(3))
        bx.add_widget(grade)
        atalhos = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        b_hoje = Factory.BotaoSec(text="Hoje")
        b_mais = Factory.BotaoSec(text="+30 dias")
        atalhos.add_widget(b_hoje)
        atalhos.add_widget(b_mais)
        bx.add_widget(atalhos)
        linha = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))
        b_canc = Factory.BotaoSec(text="Cancelar")
        b_ok = Factory.Botao(text="OK")
        linha.add_widget(b_canc)
        linha.add_widget(b_ok)
        bx.add_widget(linha)
        p = self._popup(titulo, bx, dp(560))
        hoje_d = date.today()

        def desenhar(*a):
            ano, mes, sl = estado["ano"], estado["mes"], estado["sel"]
            rot.text = f"{MESES[mes - 1]} {ano}"
            grade.clear_widgets()
            for semana in cal.Calendar(0).monthdayscalendar(ano, mes):
                for dia in semana:
                    if dia == 0:
                        grade.add_widget(Label())
                        continue
                    d = date(ano, mes, dia)
                    escolhido = d == sl
                    bt = Button(text=str(dia), font_size=sp(17),
                                background_normal="", bold=escolhido or d == hoje_d,
                                background_color=self.cor if escolhido
                                else get_color_from_hex("#FFFFFF"),
                                color=(1, 1, 1, 1) if escolhido else
                                (self.cor if d == hoje_d
                                 else get_color_from_hex("#212121")))
                    bt.bind(on_release=lambda w, d=d: escolher(d))
                    grade.add_widget(bt)

        def escolher(d):
            estado.update(sel=d, ano=d.year, mes=d.month)
            desenhar()

        def mudar_mes(k):
            m = db.somar_meses(date(estado["ano"], estado["mes"], 1), k)
            estado.update(ano=m.year, mes=m.month)
            desenhar()

        def confirmar(*a):
            p.dismiss()
            if campo is not None:
                campo.text = data_br(estado["sel"].isoformat())
            if callback:
                callback(estado["sel"])

        b_ant.bind(on_release=lambda *_: mudar_mes(-1))
        b_prox.bind(on_release=lambda *_: mudar_mes(1))
        b_hoje.bind(on_release=lambda *_: escolher(hoje_d))
        b_mais.bind(on_release=lambda *_: escolher(
            estado["sel"] + __import__("datetime").timedelta(days=30)))
        b_canc.bind(on_release=lambda *_: p.dismiss())
        b_ok.bind(on_release=confirmar)
        desenhar()
        p.open()

    def popup_parcela(self, pid):
        from kivy.factory import Factory
        b = self.db
        pc = b.parcela(pid)
        if pc is None:
            return
        v = b.venda(pc["venda_id"])
        falta = pc["valor_c"] - pc["pago_c"]
        rot = rotulo_parc(pc, v["forma"])
        bx = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        info = (f"[b]{pc['cliente']}[/b]\nVenda nº {pc['venda_id']} · parcela "
                f"{rot}\nVencimento: {data_br(pc['vencimento'])}\n"
                f"Valor: {fmt(pc['valor_c'])}   Pago: {fmt(pc['pago_c'])}")
        bx.add_widget(Factory.Rotulo(text=info, markup=True, font_size=sp(15)))
        if falta <= 0:
            pags = b.pagamentos_parcela(pid)
            txt = "\n".join(f"{data_br(g['data'])}  {fmt(g['valor_c'])}  "
                            f"{g['meio']}" for g in pags)
            bx.add_widget(Factory.Rotulo(
                text=f"[color={VERDE}][b]Parcela quitada[/b][/color]\n{txt}",
                markup=True))
            bx.add_widget(BoxLayout())
            b_rec = Factory.Botao(text="Enviar recibo")
            b_est = Factory.BotaoPerigo(text="Desfazer pagamento (estornar)")
            b_ven = Factory.BotaoSec(text="Abrir venda")
            for w in (b_rec, b_ven, b_est):
                bx.add_widget(w)
            p = self._popup("Parcela paga", bx, dp(470))

            def estornar(*a):
                p.dismiss()

                def ok():
                    b.estornar_parcela(pid)
                    self.aviso("Pagamento desfeito.")
                    self.sm.current_screen.atualizar()
                self.confirmar("Desfazer o pagamento desta parcela? Ela volta "
                               "a ficar em aberto.", ok)
            b_est.bind(on_release=estornar)
            b_rec.bind(on_release=lambda *_: (p.dismiss(), self.enviar_recibo(pid)))
        else:
            bx.add_widget(Factory.Rotulo(
                text=f"Falta pagar: [b][color={VERMELHO}]{fmt(falta)}[/color][/b]",
                markup=True, font_size=sp(17)))
            g1 = BoxLayout(size_hint_y=None, height=dp(70), spacing=dp(8))
            c_val = BoxLayout(orientation="vertical")
            c_val.add_widget(Factory.Rotulo(text="Valor recebido", font_size=sp(13)))
            valor = Factory.Campo(text=fmt_num(falta), input_type="number")
            c_val.add_widget(valor)
            c_dt = BoxLayout(orientation="vertical")
            c_dt.add_widget(Factory.Rotulo(text="Data", font_size=sp(13)))
            dt = Factory.CampoData(text=data_br(hoje()))
            c_dt.add_widget(dt)
            g1.add_widget(c_val)
            g1.add_widget(c_dt)
            bx.add_widget(g1)
            meios = b.lista_cfg("meios")
            meio = Factory.Escolha(text=meios[0] if meios else "", values=meios)
            bx.add_widget(meio)
            dica = Factory.Rotulo(markup=True, font_size=sp(13), color=get_color_from_hex("#616161"),
                                  text="Pode receber menos ou mais que a parcela. "
                                       "O que passar abate as próximas parcelas do cliente.")
            bx.add_widget(dica)

            def ver_valor(*a):
                try:
                    vc = reais_para_centavos(valor.text)
                except ValueError:
                    return
                if vc > falta:
                    try:
                        plano = b.plano_recebimento(pc["cliente_id"], vc, pid)
                        dica.text = (f"[color={VERDE}]Sobra de {fmt(vc - falta)} vai para "
                                     f"{len(plano) - 1} outra(s) parcela(s).[/color]")
                    except ValueError as e:
                        dica.text = f"[color={VERMELHO}]{e}[/color]"
                elif vc < falta:
                    dica.text = f"Pagamento parcial: ficará faltando {fmt(falta - vc)}."
            valor.bind(text=ver_valor)
            bx.add_widget(BoxLayout())
            b_ok = Factory.Botao(text="Confirmar recebimento", height=dp(54))
            linha2 = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
            b_venc = Factory.BotaoSec(text="Mudar vencimento")
            b_ven = Factory.BotaoSec(text="Abrir venda")
            linha2.add_widget(b_venc)
            linha2.add_widget(b_ven)
            bx.add_widget(b_ok)
            bx.add_widget(linha2)
            p = self._popup("Dar baixa na parcela", bx, dp(610))

            def novo_venc(*a):
                p.dismiss()

                def ok(d):
                    b.alterar_vencimento(pid, d.isoformat())
                    self.aviso(f"Novo vencimento: {data_br(d.isoformat())}")
                    self.sm.current_screen.atualizar()
                self.escolher_data(pc["vencimento"], ok,
                                   titulo="Novo vencimento da parcela")
            b_venc.bind(on_release=novo_venc)

            def confirmar(*a):
                try:
                    vc = reais_para_centavos(valor.text)
                    d = data_iso(dt.text)
                    if vc > falta:
                        plano = b.receber_valor(pc["cliente_id"], vc, d,
                                                meio.text, primeira=pid)
                        p.dismiss()
                        self.sm.current_screen.atualizar()
                        self.apos_recebimento(pc["cliente_id"], plano, vc, d,
                                              meio.text)
                        return
                    resto = b.dar_baixa(pid, vc, d, meio.text)
                except ValueError as e:
                    self.aviso(str(e) if str(e) and "could not" not in str(e)
                               else "Valor ou data inválidos.")
                    return
                p.dismiss()
                self.sm.current_screen.atualizar()
                msg = ("Parcela quitada!" if resto == 0 else
                       f"Pagamento parcial registrado. Falta {fmt(resto)}.")
                self.confirmar(msg + "\n\nDeseja enviar o recibo ao cliente?",
                               lambda: self.enviar_recibo(pid),
                               texto_ok="Enviar recibo")
            b_ok.bind(on_release=confirmar)
        b_ven.bind(on_release=lambda *_: (p.dismiss(),
                                          self.ir("venda", vid=pc["venda_id"])))
        p.open()

    def receber_cliente(self, cid):
        """Recebe um valor livre do cliente e distribui pelas parcelas
        abertas, das mais antigas para as mais novas."""
        from kivy.factory import Factory
        b = self.db
        c = b.cliente(cid)
        saldo = b.saldo_cliente(cid)
        abertas = b.parcelas("abertas", cliente_id=cid)
        if saldo <= 0 or not abertas:
            self.aviso("Este cliente não tem parcelas em aberto.")
            return
        vendas = len({p["venda_id"] for p in abertas})
        bx = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        bx.add_widget(Factory.Rotulo(
            markup=True, font_size=sp(15),
            text=(f"[b]{c['nome']}[/b]\nSaldo devedor: [b][color={VERMELHO}]"
                  f"{fmt(saldo)}[/color][/b]\n{len(abertas)} parcela(s) em aberto"
                  f" em {vendas} compra(s)")))
        g1 = BoxLayout(size_hint_y=None, height=dp(70), spacing=dp(8))
        c_val = BoxLayout(orientation="vertical")
        c_val.add_widget(Factory.Rotulo(text="Valor recebido", font_size=sp(13)))
        valor = Factory.Campo(hint_text="0,00", input_type="number")
        c_val.add_widget(valor)
        c_dt = BoxLayout(orientation="vertical")
        c_dt.add_widget(Factory.Rotulo(text="Data", font_size=sp(13)))
        dt = Factory.CampoData(text=data_br(hoje()))
        c_dt.add_widget(dt)
        g1.add_widget(c_val)
        g1.add_widget(c_dt)
        bx.add_widget(g1)
        b_tudo = Factory.BotaoSec(text=f"Quitar tudo ({fmt(saldo)})")
        bx.add_widget(b_tudo)
        meios = b.lista_cfg("meios")
        meio = Factory.Escolha(text=meios[0] if meios else "", values=meios)
        bx.add_widget(meio)
        from kivy.uix.scrollview import ScrollView
        sv = ScrollView()
        previa = Factory.Rotulo(markup=True, font_size=sp(14),
                                text="Digite o valor para ver como ele será "
                                     "abatido (das parcelas mais antigas para "
                                     "as mais novas).")
        sv.add_widget(previa)
        bx.add_widget(sv)
        b_ok = Factory.Botao(text="Confirmar recebimento", height=dp(54))
        bx.add_widget(b_ok)
        p = self._popup("Receber pagamento", bx, dp(640))

        def ver(*a):
            try:
                vc = reais_para_centavos(valor.text)
                plano = b.plano_recebimento(cid, vc)
            except ValueError as e:
                previa.text = (f"[color={VERMELHO}]{e}[/color]"
                               if valor.text.strip() and "could not" not in str(e)
                               else "")
                return
            linhas = ["[b]Será abatido assim:[/b]"]
            for it in plano:
                st = ("quita" if it["falta"] == 0
                      else f"parcial, fica {fmt(it['falta'])}")
                linhas.append(f"Compra nº {it['venda_id']}, parcela {it['rotulo']} "
                              f"({data_br(it['vencimento'])}): {fmt(it['aplicado'])}"
                              f", {st}")
            linhas.append(f"Saldo depois: [b]{fmt(saldo - vc)}[/b]")
            previa.text = "\n".join(linhas)
        valor.bind(text=ver)
        b_tudo.bind(on_release=lambda *_: setattr(valor, "text", fmt_num(saldo)))

        def confirmar(*a):
            try:
                vc = reais_para_centavos(valor.text)
                d = data_iso(dt.text)
                plano = b.receber_valor(cid, vc, d, meio.text)
            except ValueError as e:
                self.aviso(str(e) if "could not" not in str(e)
                           else "Valor ou data inválidos.")
                return
            p.dismiss()
            self.sm.current_screen.atualizar()
            self.apos_recebimento(cid, plano, vc, d, meio.text)
        b_ok.bind(on_release=confirmar)
        p.open()

    def apos_recebimento(self, cid, plano, valor_c, data, meio):
        quitadas = sum(1 for it in plano if it["falta"] == 0)
        msg = (f"Recebido {fmt(valor_c)}.\n{quitadas} parcela(s) quitada(s)"
               + (", 1 com pagamento parcial." if plano[-1]["falta"] else ".")
               + "\n\nDeseja enviar o recibo ao cliente?")
        self.confirmar(msg, lambda: self.enviar_recibo_valor(
            cid, plano, valor_c, data, meio), texto_ok="Enviar recibo")

    def enviar_recibo_valor(self, cid, plano, valor_c, data, meio):
        b = self.db
        c = b.cliente(cid)
        linhas = [f"*RECIBO - {b.cfg('negocio')}*", "",
                  f"Recebi de {c['nome']} o valor de *{fmt(valor_c)}* em "
                  f"{data_br(data)}" + (f" ({meio})" if meio else "") + ".",
                  "", "Abatido em:"]
        for it in plano:
            st = "quitada" if it["falta"] == 0 else f"resta {fmt(it['falta'])}"
            linhas.append(f"• Compra nº {it['venda_id']}, parcela {it['rotulo']}: "
                          f"{fmt(it['aplicado'])} ({st})")
        saldo = b.saldo_cliente(cid)
        linhas += ["", f"Saldo total em aberto: {fmt(saldo)}" if saldo > 0
                   else "Você não tem mais débitos comigo. Obrigado(a)!"]
        linhas += ["", b.cfg("vendedor") or b.cfg("negocio")]
        self.whatsapp(c["telefone"], "\n".join(linhas))

    def enviar_recibo(self, pid):
        b = self.db
        pc = b.parcela(pid)
        v = b.venda(pc["venda_id"])
        rot = rotulo_parc(pc, v["forma"])
        pags = b.pagamentos_parcela(pid)
        ult = pags[-1] if pags else None
        falta = pc["valor_c"] - pc["pago_c"]
        linhas = [f"*RECIBO - {b.cfg('negocio')}*", "",
                  f"Recebi de {pc['cliente']} o valor de "
                  f"*{fmt(ult['valor_c'] if ult else pc['pago_c'])}*"
                  f" em {data_br(ult['data'] if ult else hoje())}"
                  + (f" ({ult['meio']})" if ult and ult['meio'] else "") + ",",
                  f"referente à parcela {rot} da compra nº {pc['venda_id']} "
                  f"de {data_br(v['data'])}."]
        if falta > 0:
            linhas.append(f"Restante desta parcela: {fmt(falta)}.")
        saldo = b.saldo_cliente(pc["cliente_id"])
        linhas += ["", f"Saldo total em aberto: {fmt(saldo)}" if saldo > 0
                   else "Você não tem mais débitos comigo. Obrigado(a)!"]
        assin = b.cfg("vendedor") or b.cfg("negocio")
        linhas += ["", assin]
        self.whatsapp(pc["telefone"], "\n".join(linhas))

    # --------------------------------------------------- arquivos/Android
    def nome_arquivo(self, s):
        import unicodedata
        s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
        s = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in s)
        return s.strip("_") or "arquivo"

    def logo_px(self):
        """Pixels da logo para o PDF: (w, h, rgb, alfa) ou None."""
        if not self.logo or not os.path.exists(self.logo):
            return None
        cache = getattr(self, "_logo_cache", None)
        if cache and cache[0] == self.logo:
            return cache[1]
        try:
            from kivy.core.image import Image as CoreImage
            from pdfmini import rgba_para_pdf
            tex = CoreImage(self.logo, nocache=True).texture
            px = rgba_para_pdf(tex.width, tex.height, tex.pixels,
                               de_baixo=tex.flip_vertical is False)
        except Exception as e:
            print("logo pdf:", e)
            px = None
        self._logo_cache = (self.logo, px)
        return px

    def pasta_saida(self):
        if ANDROID:
            p = os.path.join(self.user_data_dir, "saida")
        else:
            p = os.path.join(os.getcwd(), "saida")
        os.makedirs(p, exist_ok=True)
        return p

    def compartilhar_arquivo(self, caminho):
        if not ANDROID:
            self.aviso(f"Arquivo salvo em:\n{caminho}")
            return
        try:
            from androidstorage4kivy import SharedStorage, ShareSheet
            uri = SharedStorage().copy_to_shared(caminho)
            if uri is None:
                raise RuntimeError("não foi possível copiar o arquivo")
            ShareSheet().share_file(uri)
        except Exception as e:
            self.aviso(f"Não consegui compartilhar: {e}")

    def compartilhar_texto(self, texto):
        if not ANDROID:
            print(texto)
            self.aviso("Texto pronto para compartilhar (veja o console).")
            return
        try:
            from androidstorage4kivy import ShareSheet
            ShareSheet().share_plain_text(texto)
        except Exception as e:
            self.aviso(f"Não consegui compartilhar: {e}")

    def abrir_url(self, url):
        if not ANDROID:
            import webbrowser
            print("URL:", url)
            try:
                webbrowser.open(url)
            except Exception:
                pass
            return True
        try:
            from jnius import autoclass
            Intent = autoclass("android.content.Intent")
            Uri = autoclass("android.net.Uri")
            act = autoclass("org.kivy.android.PythonActivity").mActivity
            it = Intent(Intent.ACTION_VIEW, Uri.parse(url))
            act.startActivity(it)
            return True
        except Exception as e:
            print("abrir_url:", e)
            return False

    def whatsapp(self, telefone, texto):
        """Abre o WhatsApp do cliente com a mensagem; sem telefone, usa a
        folha de compartilhamento do Android."""
        dig = "".join(ch for ch in (telefone or "") if ch.isdigit())
        if dig.startswith("0"):
            dig = dig.lstrip("0")
        if len(dig) in (10, 11):
            dig = "55" + dig
        if len(dig) >= 12:
            from urllib.parse import quote
            if self.abrir_url(f"https://wa.me/{dig}?text={quote(texto)}"):
                return
        self.compartilhar_texto(texto)

    def escolher_arquivo(self, mime, callback):
        """Abre o seletor de arquivos; callback(caminho_local)."""
        if ANDROID:
            try:
                from androidstorage4kivy import Chooser, SharedStorage

                def recebido(uris):
                    try:
                        if not uris:
                            return
                        local = SharedStorage().copy_from_shared(uris[0])
                        Clock.schedule_once(lambda dt: callback(local), 0)
                    except Exception as e:
                        Clock.schedule_once(
                            lambda dt: self.aviso(f"Erro ao abrir arquivo: {e}"), 0)
                self._chooser = Chooser(recebido)
                self._chooser.choose_content(mime)
            except Exception as e:
                self.aviso(f"Seletor indisponível: {e}")
            return
        # desktop: seletor do Kivy
        from kivy.uix.filechooser import FileChooserListView
        from kivy.factory import Factory
        bx = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(6))
        fc = FileChooserListView(path=os.path.expanduser("~"))
        bx.add_widget(fc)
        ok = Factory.Botao(text="Usar arquivo selecionado")
        bx.add_widget(ok)
        p = self._popup("Escolha o arquivo", bx, Window.height * .85)

        def usar(*a):
            if fc.selection:
                p.dismiss()
                callback(fc.selection[0])
        ok.bind(on_release=usar)
        p.open()

    def escolher_logo(self):
        def recebido(caminho):
            if not caminho or not os.path.exists(caminho):
                return
            ext = os.path.splitext(caminho)[1].lower() or ".png"
            if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"):
                ext = ".png"
            destino = os.path.join(self.user_data_dir,
                                   f"logo_{int(time.time())}{ext}")
            shutil.copy(caminho, destino)
            antigo = self.db.cfg("logo")
            if antigo and os.path.exists(antigo) and antigo != destino:
                try:
                    os.remove(antigo)
                except OSError:
                    pass
            self.db.set_cfg("logo", destino)
            self.carregar_identidade()
            self.aviso("Logo atualizada.")
        self.escolher_arquivo("image/*", recebido)

    def remover_logo(self):
        antigo = self.db.cfg("logo")
        self.db.set_cfg("logo", "")
        if antigo and os.path.exists(antigo):
            try:
                os.remove(antigo)
            except OSError:
                pass
        self.carregar_identidade()

    def fazer_backup(self):
        nome = f"caderneta_backup_{date.today().strftime('%Y%m%d')}.zip"
        caminho = os.path.join(self.pasta_saida(), nome)
        tmp = os.path.join(self.pasta_saida(), "copia.db")
        # cópia consistente do banco
        dst = sqlite3.connect(tmp)
        self.db.con.backup(dst)
        dst.close()
        with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(tmp, "caderneta.db")
            lg = self.db.cfg("logo")
            if lg and os.path.exists(lg):
                z.write(lg, "logo" + os.path.splitext(lg)[1])
        os.remove(tmp)
        self.compartilhar_arquivo(caminho)

    def restaurar_backup(self):
        def recebido(caminho):
            try:
                with zipfile.ZipFile(caminho) as z:
                    nomes = z.namelist()
                    if "caderneta.db" not in nomes:
                        raise ValueError("arquivo não é um backup da Caderneta")
                    tmpdir = os.path.join(self.user_data_dir, "restaurar")
                    shutil.rmtree(tmpdir, ignore_errors=True)
                    z.extractall(tmpdir)
                novo = os.path.join(tmpdir, "caderneta.db")
                t = sqlite3.connect(novo)
                t.execute("SELECT COUNT(*) FROM clientes").fetchone()
                n = t.execute("SELECT COUNT(*) FROM vendas").fetchone()[0]
                t.close()
            except Exception as e:
                self.aviso(f"Backup inválido: {e}")
                return

            def ok():
                self.db.fechar()
                shutil.copy(novo, self.caminho_db)
                self.db = db.Banco(self.caminho_db)
                logo = [x for x in os.listdir(tmpdir) if x.startswith("logo")]
                if logo:
                    dest = os.path.join(self.user_data_dir,
                                        f"logo_{int(time.time())}"
                                        f"{os.path.splitext(logo[0])[1]}")
                    shutil.copy(os.path.join(tmpdir, logo[0]), dest)
                    self.db.set_cfg("logo", dest)
                else:
                    self.db.set_cfg("logo", "")
                shutil.rmtree(tmpdir, ignore_errors=True)
                self.carregar_identidade()
                self.historico = []
                self.ir("inicio")
                self.historico = []
                self.aviso("Backup restaurado.")
            self.confirmar(f"O backup tem {n} venda(s). Restaurar vai SUBSTITUIR "
                           "todos os dados atuais deste celular. Continuar?", ok,
                           texto_ok="Restaurar")
        self.escolher_arquivo("*/*", recebido)


if __name__ == "__main__":
    Caderneta().run()
