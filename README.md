# Gerador de Currículo em PDF

[![Testes](https://github.com/danieltvrs-dev/curriculo-pdf/actions/workflows/testes.yml/badge.svg)](https://github.com/danieltvrs-dev/curriculo-pdf/actions/workflows/testes.yml)

**Demo ao vivo:** https://curriculo-pdf-eight.vercel.app

Aplicação fullstack para montar um currículo a partir de um formulário e baixar como PDF otimizado para sistemas ATS (Applicant Tracking Systems). Cada usuário tem sua conta, salva quantos currículos quiser, e pode regerar em três templates visuais diferentes.

Projeto pessoal de estudo e portfólio. Construído passo a passo, em conversa com IA, com foco em entender cada decisão técnica.

> **Nota sobre a demo:** o backend roda no plano gratuito do Render, que coloca o servidor pra dormir após 15 minutos sem requests. A primeira request depois disso pode demorar 30 a 60 segundos pra acordar. Depois, fica responsivo normalmente.

> Stack: React + TypeScript + Tailwind no front, Python + FastAPI + SQLAlchemy no back, ReportLab para gerar PDF, Google Gemini para melhorar textos com IA.

---

## Funcionalidades

- **Cadastro e login** com senha bcrypt, access token JWT curto + refresh token em cookie httpOnly (revogável no backend).
- **Entrar como visitante**: um clique na tela de login cria uma conta temporária, sem cadastro, para quem só quer testar. Funciona tudo, e a conta é apagada depois de 24 horas junto com os currículos.
- **CRUD de currículos** por usuário, persistido em banco (SQLite local, PostgreSQL pronto para deploy).
- **Editor completo** com seções de Dados Pessoais, Resumo Profissional, Experiência, Formação, Habilidades, Projetos, Idiomas e Certificações.
- **Gerador de PDF ATS-friendly**: uma coluna, fonte Helvetica, hierarquia textual clara, sem ícones decorativos.
- **3 templates visuais**: Clássico (sóbrio), Moderno (azul, com linha decorativa) e Compacto (mais conteúdo por página). Todos ATS-compatíveis.
- **Melhorar com IA** no resumo profissional e descrições de experiência/projeto. Mostra "Antes / Depois" em um modal antes de aceitar.
- **Revisão com IA usando tool calling**: no fim do editor, você cola a descrição de uma vaga (opcional) e a IA sugere melhorias no resumo e nas experiências, além de apontar as palavras-chave da vaga que faltam. O modelo chama funções Python para analisar o currículo antes de responder. Detalhes na seção [Revisão com IA](#revisão-com-ia).
- **TagInput** com chips removíveis para tecnologias e habilidades.
- **Autosave** em localStorage no editor, sem perder o que digitou.
- **Feedback visual** com banners e mensagens claras de erro/sucesso.
- **Validações automáticas** com Pydantic no backend, validação leve no frontend para UX rápida.

---

## Stack

### Frontend
- **React 18** com **Vite**
- **TypeScript** (configuração didática, strict desligado)
- **TailwindCSS** para estilização
- **React Router v6** para roteamento
- **Axios** com interceptor para anexar JWT automaticamente
- **Context API** para autenticação

### Backend
- **Python 3.13** com **FastAPI**
- **Pydantic** para validação de schemas
- **SQLAlchemy 2.0** (modo declarativo com `Mapped[]`)
- **SQLite** local, **PostgreSQL** pronto para produção (psycopg2-binary)
- **passlib + bcrypt** para hash de senha
- **python-jose** para JWT
- **ReportLab** para geração de PDF
- **google-genai** para chamadas ao Gemini

### IA
- **Google Gemini 2.5 Flash** via free tier oficial (sem cartão de crédito).
- Chave de API guardada apenas no `.env` do backend, nunca exposta ao frontend.

---

## Como rodar localmente

### Pré-requisitos

- **Python 3.11+**
- **Node.js 18+**
- **Git**

### 1. Clone o repositório

```bash
git clone https://github.com/danieltvrs-dev/curriculo-pdf.git
cd curriculo-pdf
```

### 2. Backend

**Em qualquer sistema:**

```bash
cd backend
python -m venv venv
```

**Ative o ambiente virtual:**

- **Windows (PowerShell):** `.\venv\Scripts\Activate.ps1`
- **Linux/macOS:** `source venv/bin/activate`

Se aparecer `(venv)` no início do prompt, ativou.

**Instale as dependências e configure o `.env`:**

```bash
pip install -r requirements.txt
```

**Windows:** `copy .env.example .env`
**Linux/macOS:** `cp .env.example .env`

Edite o `backend/.env` e configure pelo menos:

- `JWT_SECRET`: qualquer string longa e aleatória (gere com `python -c "import secrets; print(secrets.token_urlsafe(64))"`).
- `GOOGLE_API_KEY`: opcional. Necessária só para a feature de "Melhorar com IA". Pegue em [aistudio.google.com](https://aistudio.google.com/apikey) (free tier, sem cartão).

**Suba o servidor:**

```bash
uvicorn app.main:app --reload --reload-dir app
```

API em `http://localhost:8000`. Documentação interativa em `http://localhost:8000/docs`.

### 3. Frontend

**Em outro terminal:**

```bash
cd frontend
npm install
```

**Windows:** `copy .env.example .env`
**Linux/macOS:** `cp .env.example .env`

```bash
npm run dev
```

Interface em `http://localhost:5173`.

---

## Como rodar os testes

O backend tem testes automatizados com pytest. Eles cobrem as rotas (com o `TestClient` do FastAPI), a validação dos schemas Pydantic e a geração do PDF nos três templates.

Com o ambiente virtual do backend ativado:

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

O `pytest` já mostra no final o relatório de cobertura, com as linhas que nenhum teste executou.

Alguns detalhes de como os testes foram montados:

- **Não precisam de banco configurado.** Cada teste roda num SQLite em memória, criado do zero e descartado no final, então um teste não interfere no outro. Isso fica no `tests/conftest.py`.
- **Não chamam a API do Gemini.** As rotas de IA usam um cliente falso no lugar do modelo (`monkeypatch` ou `dependency_overrides`), então não gastam cota nem precisam de chave. O `conftest.py` ainda deixa a `GOOGLE_API_KEY` vazia, para a chave do seu `.env` nunca chegar aos testes.
- **Rodam no GitHub Actions** em todo push e pull request (`.github/workflows/testes.yml`). O job falha se algum teste quebrar ou se a cobertura cair abaixo de 70%.

Para rodar só um arquivo ou só um teste:

```bash
pytest tests/test_gerador_pdf.py
pytest -k refresh
```

---

## Revisão com IA

A rota `POST /curriculos/revisar` recebe o currículo e, se quiser, a descrição de uma vaga. Ela devolve sugestões curtas para o resumo profissional e para as descrições de experiência, além das palavras-chave da vaga que não aparecem no currículo.

No site, ela fica na seção **Revisão com IA**, no fim do editor. O botão só habilita com os campos obrigatórios preenchidos, e o resultado aparece na própria página, não num modal: a IA não reescreve nada, então a ideia é ler as sugestões enquanto edita os campos.

### O que é o tool calling aqui

Em vez de mandar tudo num prompt e torcer para o modelo contar caracteres ou comparar listas direito, o modelo recebe a descrição de duas **ferramentas**, que são funções Python comuns:

- `analisar_secoes`: diz quais seções do currículo estão vazias ou curtas demais (resumo com menos de 150 caracteres, experiência sem tecnologias, poucas habilidades etc).
- `extrair_palavras_chave`: tira as palavras relevantes do texto da vaga e separa as que já estão no currículo das que faltam. Só é oferecida quando a requisição traz uma vaga.

O modelo decide quando precisa de cada uma. O fluxo fica em `services/revisor_ia.py`:

1. O backend abre a conversa com as instruções e a definição das ferramentas (nome, descrição e JSON Schema dos parâmetros).
2. Envia o currículo e a vaga. Os dados pessoais (email, telefone, links) ficam de fora, porque não ajudam na revisão.
3. Se o modelo responde pedindo uma ferramenta, o Python executa, manda o resultado de volta e espera a próxima resposta. Isso se repete por no máximo 5 rodadas, para um modelo que não para de pedir ferramentas não prender a requisição.
4. Quando o modelo responde em texto, esse texto precisa ser um JSON no formato do schema `RevisaoModelo`. Se não for, a rota responde 502 em vez de repassar qualquer coisa.

O cliente do LLM fica isolado em `services/llm.py`, atrás de um `Protocol`. O loop só conhece essa interface, então trocar o Gemini por outro provedor é escrever uma classe nova, e nos testes entra um cliente falso que segue um roteiro de respostas.

### Exemplo

```bash
curl -X POST http://localhost:8000/curriculos/revisar \
  -H "Content-Type: application/json" \
  -d '{
    "curriculo": {
      "dados_pessoais": {"nome_completo": "Pessoa Ficticia", "email": "ficticia@exemplo.com",
                         "telefone": "(11) 90000-0000", "cidade": "Sao Paulo/SP"},
      "resumo_profissional": "Estudante de ADS que gosta de programar em Python e criar APIs.",
      "experiencias": [{"empresa": "Loja Exemplo", "cargo": "Estagiario de TI",
                        "data_inicio": "2024-02-01",
                        "descricao": "Fiz um sistema interno de estoque.", "tecnologias": []}],
      "formacoes": [{"instituicao": "Faculdade Exemplo", "curso": "ADS",
                     "nivel": "Tecnologo", "data_inicio": "2023-02-01"}],
      "habilidades": ["Python", "Git"]
    },
    "texto_vaga": "Estagio em backend: Python, FastAPI, testes com pytest, Docker e PostgreSQL."
  }'
```

Resposta real do Gemini 2.5 Flash para essa requisição:

```json
{
  "sugestoes_resumo": [
    "Expanda o resumo mencionando o seu foco em desenvolvimento backend e tecnologias como Python.",
    "Inclua seu objetivo de atuar com APIs e seu conhecimento em ferramentas como Git."
  ],
  "sugestoes_experiencias": [
    {
      "indice": 0,
      "empresa": "Loja Exemplo",
      "sugestao": "Detalhe as tecnologias usadas no sistema interno de estoque, como frameworks e banco de dados."
    },
    {
      "indice": 0,
      "empresa": "Loja Exemplo",
      "sugestao": "Adicione quais funcionalidades o sistema possuia e o impacto dele para a rotina da loja."
    }
  ],
  "palavras_chave_ausentes": ["fastapi", "pytest", "docker", "postgresql"],
  "ferramentas_usadas": ["analisar_secoes", "extrair_palavras_chave"]
}
```

O campo `ferramentas_usadas` é preenchido pelo backend, não pelo modelo: mostra quais ferramentas foram de fato executadas, na ordem.

### Erros

| Situação | Status |
|---|---|
| `GOOGLE_API_KEY` não configurada | 503 |
| Limite de uso do Gemini atingido | 429 |
| Falha na API, resposta fora do formato ou mais de 5 rodadas | 502 |
| Currículo inválido ou vaga com mais de 5000 caracteres | 422 |

---

## Variáveis de ambiente

### `backend/.env`

| Variável | Obrigatório | Descrição |
|---|---|---|
| `APP_ENV` | não | Ambiente da aplicação (development/production) |
| `DATABASE_URL` | não | URL do banco. Padrão: SQLite local (`sqlite:///./curriculo_pdf.db`) |
| `CORS_ORIGINS` | não | Origens permitidas no CORS. Padrão: `http://localhost:5173` |
| `JWT_SECRET` | **sim** | Chave para assinar tokens JWT |
| `JWT_ALGORITHM` | não | Algoritmo do JWT. Padrão: `HS256` |
| `ACCESS_TOKEN_EXPIRA_MINUTOS` | não | Validade do access token. Padrão: `15` |
| `REFRESH_TOKEN_EXPIRA_MINUTOS` | não | Validade do refresh token. Padrão: `43200` (30 dias) |
| `VISITANTE_DURACAO_HORAS` | não | Depois de quantas horas a conta de visitante é apagada. Padrão: `24` |
| `COOKIE_SECURE` | não | `true` em produção (HTTPS), `false` em dev local |
| `COOKIE_SAMESITE` | não | `lax` em mesmo site, `none` em cross-site (exige HTTPS) |
| `GOOGLE_API_KEY` | apenas para IA | Chave do Google AI Studio |
| `GEMINI_MODEL` | não | Modelo Gemini. Padrão: `gemini-2.5-flash` |

### `frontend/.env`

| Variável | Obrigatório | Descrição |
|---|---|---|
| `VITE_API_URL` | não | URL base do backend. Padrão: `http://localhost:8000` |

---

## Estrutura do projeto

```
curriculo-pdf/
├── backend/
│   ├── app/
│   │   ├── main.py                 ponto de entrada do FastAPI
│   │   ├── database.py             engine + SessionLocal + get_db
│   │   ├── dependencies.py         get_current_user (proteção de rotas)
│   │   ├── models/                 modelos SQLAlchemy (User, Curriculo, RefreshToken)
│   │   ├── schemas/                schemas Pydantic
│   │   ├── routers/                endpoints HTTP por tema
│   │   │   ├── auth.py             /auth/registrar, /auth/login, /auth/refresh, /auth/logout, /auth/me
│   │   │   ├── curriculo.py        /curriculos (PDF anônimo) e /curriculos/revisar
│   │   │   ├── meus_curriculos.py  /meus-curriculos (CRUD protegido)
│   │   │   └── ia.py               /ia/melhorar-* (proxy seguro pro Gemini)
│   │   └── services/               regras de negócio
│   │       ├── auth.py             hash bcrypt + access JWT + refresh token + config cookie
│   │       ├── gerador_pdf.py      despachador de templates
│   │       ├── templates/          comum.py + classico.py + moderno.py + compacto.py
│   │       ├── melhorador_ia.py    chamadas ao Gemini dos botões "Melhorar com IA"
│   │       ├── llm.py              cliente LLM isolado (Protocol + implementação Gemini)
│   │       ├── ferramentas_revisao.py  ferramentas que o modelo pode chamar
│   │       └── revisor_ia.py       loop de tool calling da revisão
│   ├── tests/                      testes pytest (conftest.py com as fixtures)
│   ├── requirements.txt
│   ├── requirements-dev.txt        pytest, pytest-cov e httpx
│   ├── pytest.ini
│   └── .env.example
├── .github/workflows/
│   ├── testes.yml                  roda o pytest em push e pull request
│   └── keep-alive.yml              pinga o /saude todo dia (Supabase gratuito)
├── frontend/
│   ├── src/
│   │   ├── App.tsx                 BrowserRouter + AuthProvider
│   │   ├── main.tsx                ponto de entrada do Vite
│   │   ├── contexts/               AuthContext
│   │   ├── hooks/                  usePersistencia (localStorage)
│   │   ├── pages/                  Login, Cadastro, MeusCurriculos, EditorCurriculo
│   │   ├── components/
│   │   │   ├── ProtectedRoute.tsx
│   │   │   ├── form/               sub-componentes das seções do editor
│   │   │   └── ui/                 Input, Textarea, Select, Button, Modal, Banner, TagInput
│   │   ├── services/               api (axios), auth, meusCurriculos, ia
│   │   ├── types/                  tipos espelhando schemas do back
│   │   └── utils/                  curriculoVazio, prepararEnvio, validacao
│   ├── package.json
│   ├── tsconfig.json
│   └── .env.example
└── README.md
```

---

## Decisões de design

### Por que ATS-friendly?

Grandes empresas usam software para filtrar currículos antes de um humano olhar. Layouts em duas colunas, ícones decorativos e fontes exóticas confundem o parser. Um currículo bonito mas mal parseado é descartado.

Por isso o gerador segue regras estritas:
- Uma única coluna
- Fonte Helvetica padrão
- Cabeçalhos textuais em MAIÚSCULAS (parser reconhece como seção)
- Datas em formato consistente (`MM/AAAA`)
- Tecnologias e habilidades como texto separado por vírgula, nunca como tabelas ou tags coloridas
- Margens generosas (≥ 1,5 cm)

O template "Moderno" adiciona cor decorativa mas mantém todas as regras de parsing.

### Por que SQLite local?

Em desenvolvimento, instalar PostgreSQL é fricção desnecessária. SQLite é um arquivo, criado automaticamente pelo SQLAlchemy no primeiro startup. O código é idêntico ao do PostgreSQL graças ao ORM. Para produção, basta trocar a `DATABASE_URL`.

### Por que Google Gemini para a IA?

Anthropic Claude e OpenAI exigem cartão de crédito para gerar chave da API. Gemini tem free tier oficial (15 chamadas/min, 1500/dia) sem cobrança. Para um projeto de portfólio, é mais que suficiente.

### Por que access token + refresh token em cookie httpOnly?

A primeira versão da auth usava um JWT longo guardado em `localStorage`. Era didática mas tinha duas fragilidades reais: vulnerável a XSS (qualquer JS injetado lê o token) e não permitia logout efetivo (o token continuava válido até expirar).

A versão atual usa o padrão moderno da indústria:

- **Access token** (JWT) com vida **curta** (15 min). Vive em memória do React, anexado no header `Authorization` automaticamente. Se vazar, janela de risco é curta.
- **Refresh token** opaco com vida **longa** (30 dias). Vai num **cookie httpOnly**, inacessível por JavaScript. O backend armazena só o hash SHA-256, igual senha.
- **Rotação a cada refresh:** o token antigo é revogado, um novo é emitido. Defesa contra replay.
- **Logout real:** o backend marca o refresh como `revogado_em` no banco. Próxima tentativa de refresh falha.

O interceptor do axios faz o refresh transparente quando uma request volta 401: chama `/auth/refresh`, recebe novo access, retenta a request original. O usuário não percebe nada.

### Por que `dados: JSON` em vez de normalizar?

Cada currículo é usado todo de uma vez (gerar PDF). Não tem caso de uso de consultar "todos os usuários com habilidade X". Por isso o `dados` é uma coluna JSON, evitando 6 tabelas relacionais que ninguém consulta separadamente. Trade-off claro: ganho em simplicidade, perda em consultas analíticas (não precisamos).

### Como funciona a conta de visitante?

O visitante é um usuário comum, criado na hora pela rota `POST /auth/visitante`, que já devolve o login pronto (access token e cookie de refresh). Por isso o resto do sistema não precisou mudar: salvar, listar, gerar PDF e usar a IA funcionam igual.

- **Como o backend sabe quem é visitante:** pelo email, que é aleatório e termina em `@visitante.example`. O domínio `.example` é reservado por norma (RFC 2606) e nunca vai existir de verdade. Marcar pelo email evitou uma coluna nova, que exigiria migração no banco de produção. O cadastro normal recusa esse domínio.
- **Como as contas somem:** toda vez que um visitante novo entra, o backend apaga os visitantes com mais de `VISITANTE_DURACAO_HORAS` (padrão 24), junto com currículos e refresh tokens. Não precisa de agendador.
- **Limitação conhecida:** não há limite de quantos visitantes alguém pode criar. Para um projeto de portfólio isso basta, mas num produto real entraria um rate limit por IP.

---

## Como funciona o fluxo principal

1. Usuário cadastra/loga → backend devolve **access token** no body (vai pra memória do React) e **refresh token** num cookie httpOnly.
2. Interceptor do axios anexa `Authorization: Bearer <access_token>` em toda request.
3. Backend valida o JWT em `get_current_user` (dependência), busca o User no banco.
4. Quando o access expira, o interceptor pega o 401, chama `/auth/refresh` (browser envia o cookie automaticamente), recebe novo access e retenta a request original. O usuário não percebe.
4. Usuário preenche o formulário, clica em **Salvar e baixar PDF**.
5. Frontend faz `POST /meus-curriculos` com os dados e recebe o registro persistido.
6. Modal abre para escolher o template (Clássico, Moderno, Compacto).
7. Frontend faz `GET /meus-curriculos/{id}/pdf?template=X` com `responseType: 'blob'`.
8. Backend valida ownership (currículo pertence ao usuário), gera bytes do PDF com o template escolhido, retorna com `Content-Disposition: attachment`.
9. Frontend cria URL temporária do Blob, simula clique em anchor invisível, baixa o arquivo.

Para a feature de IA:
1. Usuário escreve um resumo no editor.
2. Clica em **✨ Melhorar com IA**.
3. Frontend chama `POST /ia/melhorar-resumo` com o texto.
4. Backend monta o prompt (mantenha o sentido, não invente nada, otimize para ATS), chama Gemini, devolve só o texto.
5. Frontend mostra modal "Antes / Depois" para o usuário aceitar ou descartar.

---

## Deploy em produção

Stack recomendada (free tier permanente):

| Camada | Serviço |
|---|---|
| Backend | [Render](https://render.com) |
| Frontend | [Vercel](https://vercel.com) |
| PostgreSQL | [Supabase](https://supabase.com) |

### 1. PostgreSQL no Supabase

1. Cria conta em [supabase.com](https://supabase.com) (login com GitHub).
2. **New project**: dá um nome, define senha forte do banco, escolhe região próxima (ex: `sa-east-1` São Paulo).
3. Espera ~2 minutos pro projeto provisionar.
4. **Project Settings → Database → Connection string → URI (sessão)**: copia a URL. Substitui `[YOUR-PASSWORD]` pela senha que você definiu.

### 2. Backend no Render

1. Cria conta em [render.com](https://render.com) (login com GitHub).
2. **New +** → **Web Service** → conecta o repositório do GitHub.
3. Configurações:
   - **Name:** `curriculo-pdf-api` (ou outro)
   - **Region:** próxima de você
   - **Root Directory:** `backend`
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Plan:** Free
4. **Environment Variables** (clica em "Advanced"):

   ```
   DATABASE_URL=<URL copiada do Supabase>
   JWT_SECRET=<gere com: python -c "import secrets; print(secrets.token_urlsafe(64))">
   JWT_ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRA_MINUTOS=15
   REFRESH_TOKEN_EXPIRA_MINUTOS=43200
   COOKIE_SECURE=true
   COOKIE_SAMESITE=none
   CORS_ORIGINS=https://<seu-app>.vercel.app
   GOOGLE_API_KEY=<opcional, se quiser IA>
   GEMINI_MODEL=gemini-2.5-flash
   APP_ENV=production
   ```

   > `CORS_ORIGINS` você só preenche depois de fazer deploy no Vercel e ter a URL.

5. **Create Web Service**. Espera ~5-10 minutos do primeiro build.
6. Quando estiver no ar, anota a URL (ex: `https://curriculo-pdf-api.onrender.com`).

### 3. Frontend no Vercel

1. Cria conta em [vercel.com](https://vercel.com) (login com GitHub).
2. **Add New → Project** → escolhe o repositório.
3. Configurações:
   - **Framework Preset:** Vite (detecta sozinho)
   - **Root Directory:** `frontend`
   - **Build Command:** `npm run build` (auto)
   - **Output Directory:** `dist` (auto)
4. **Environment Variables**:

   ```
   VITE_API_URL=https://<seu-backend>.onrender.com
   ```

5. **Deploy**. Espera 1-2 minutos.
6. Anota a URL (ex: `https://curriculo-pdf-frontend.vercel.app`).

### 4. Ajuste fino do CORS

Volta no Render, edita a variável `CORS_ORIGINS` colocando a URL real do Vercel:

```
CORS_ORIGINS=https://curriculo-pdf-frontend.vercel.app
```

Salva. O Render reinicia automaticamente em ~30 segundos.

### 5. Teste

Abre a URL do Vercel, cria uma conta, gera um currículo. Tudo funcionando ponta a ponta em HTTPS, cookie cross-site, banco gerenciado.

### Limitações do free tier

- **Render free:** o servidor dorme após 15 min sem requests. A primeira request após isso demora 30-60s pra acordar. Pra portfolio é aceitável; pra produção real, upgrade pro plano starter.
- **Supabase free:** 500 MB de banco, suficiente pra milhares de currículos.
- **Vercel free:** sem limite prático pra portfolio.

---

## Roadmap

### Concluído

**Fase 1: MVP anônimo end-to-end:**
- Schemas Pydantic do currículo
- Rota POST de geração de PDF
- Gerador ATS-friendly com ReportLab
- Formulário no React
- Integração axios + download
- Banner de feedback + autosave + botão limpar
- Botão "Melhorar com IA" no resumo profissional

**Fase 2: Autenticação e persistência:**
- Modelos User e Curriculo (SQLAlchemy + SQLite)
- Hash bcrypt + JWT + endpoints `/auth/*`
- CRUD protegido em `/meus-curriculos`
- React Router + Context de autenticação + rotas protegidas
- Telas Login, Cadastro, Meus Currículos, Editor

**Extras:**
- IA também em descrição de Experiência e Projeto
- Campos de Idiomas e Certificações
- 3 templates de PDF (Clássico, Moderno, Compacto)
- Refresh token + cookie httpOnly com rotação a cada refresh
- Testes automatizados com pytest e GitHub Actions
- Revisão com IA usando tool calling (`POST /curriculos/revisar`), com seção própria no editor

### Próximos

- Mais templates de PDF
- Preview do PDF antes de baixar
- Exportar/importar currículo em JSON
- Compartilhar currículo via link público (read-only)
- Internacionalização (currículo em inglês)

---

## Autoria

Construído por [Daniel Tavares](https://github.com/danieltvrs-dev) como projeto de estudo durante a graduação em Análise e Desenvolvimento de Sistemas. 
