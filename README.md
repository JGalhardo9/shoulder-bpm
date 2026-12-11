<div align="center">

# BPM lite

**Motor genérico de processos: a TI desenha, as pessoas preenchem e acompanham, e o trabalho operacional roda pelas stored procedures que já existem no SQL Server.**

[![CI](https://github.com/JGalhardo9/shoulder-bpm/actions/workflows/ci.yml/badge.svg)](https://github.com/JGalhardo9/shoulder-bpm/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Fase](https://img.shields.io/badge/fase-protótipo-f59e0b)

</div>

---

## Sumário

- [Por que existe](#por-que-existe)
- [Situação atual](#situação-atual)
- [Funcionalidades](#funcionalidades)
- [Arquitetura](#arquitetura)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Como rodar](#como-rodar)
- [Configuração](#configuração)
- [Ambientes e caminho de um processo até a produção](#ambientes-e-caminho-de-um-processo-até-a-produção)
- [Testes e qualidade](#testes-e-qualidade)
- [Segurança e regras do banco](#segurança-e-regras-do-banco)
- [Roteiro](#roteiro)
- [Contribuindo](#contribuindo)

---

## Por que existe

A plataforma de BPM atual separa a criação de um processo em várias telas (processos, workflows, formulários, componentes), exige configuração técnica a cada processo e deixa tarefas sem prazo e sem responsável. O BPM lite a substitui com alguns princípios:

| Princípio | O que significa |
| --- | --- |
| **Genérico** | Nenhum processo é programado. Cada um existe só como dados: definição do fluxo e formulário, criados no construtor. |
| **A TI só cria processos** | Não há tarefa manual da TI dentro dos fluxos; ela só é acionada quando uma automação falha. |
| **Procedures são a única integração** | Listas do formulário e ações do fluxo são procedures do SQL Server. O sistema lê os parâmetros sozinho. |
| **Simples para quem usa** | Busca em linguagem natural, formulário em passos, salvamento automático e sempre visível com quem está o pedido e até quando. |
| **Toda tarefa tem dono e prazo** | O responsável é sempre uma função ("Gerência Comercial da loja do pedido"), nunca uma pessoa fixa. |
| **Versões imutáveis** | Publicar cria uma versão nova; um pedido aberto termina na versão em que começou. |
| **Seguro por padrão** | Auditoria, histórico, anexos, comentários e prazos ligados em todo processo. |

A especificação completa, com todas as decisões e o histórico delas, está em [`CLAUDE.md`](CLAUDE.md), a fonte única do projeto.

## Situação atual

> [!IMPORTANT]
> O projeto está na fase de **protótipo** para apresentação. Ele **não conecta em nenhum banco**: usuários, processos e pedidos ficam na memória da API (e num arquivo local em desenvolvimento), e as procedures são **simuladas**. O login é o de desenvolvimento; o Okta já está implementado e entra quando a infraestrutura liberar o aplicativo.

Quatro processos de exemplo vêm prontos, recriados com nomes e dados **fictícios**:

| Código | Processo | O que demonstra |
| --- | --- | --- |
| **TIC.01** | Liberação de acessos | Formulário com objetos de banco e automação direta, sem aprovação |
| **CML.01** | Alteração de vendedores nos tickets | Tabelas de itens, anexos, aprovação com prazo, tarefa por loja e exportação de dados |
| **RHU.01** | Desligamento de pessoal | Dois inícios, escalonamento por prazo vencido, reprovar que devolve, campos por etapa e abertura de outro processo |
| **CML.04** | Vale-troca e bonificação | Botões que carregam tabelas de itens e calculam o vale, abas que somem conforme a resposta, aprovação e automação cuja resposta (o código do vale) volta para o pedido |

## Funcionalidades

### Workspace (quem usa)

- **Processos:** busca em linguagem natural e os processos que a pessoa pode abrir, agrupados por área, com a versão em produção.
- **Preencher:** formulário em abas com barra de progresso, campos condicionais, valores automáticos, máscaras (CPF, CNPJ, celular ou personalizada), listas vindas do banco, anexos, salvamento automático e um resumo final mostrando quem vai aprovar e o prazo.
- **Pendências:** as tarefas da pessoa, atrasadas primeiro. Uma tarefa de uma função com várias pessoas tem **"Pegar para mim"** e **"Devolver para a função"**.
- **Acompanhar:** os pedidos da pessoa com o progresso, a linha do tempo, os comentários e os anexos.
- **Sino de avisos:** tarefa nova, pedido cancelado, erro de automação e cada novidade no histórico dos pedidos em que a pessoa está.
- **E-mails automáticos** nas ações principais (tarefa nova, aprovado, reprovado, concluído, cancelado, erro).

### Construtor (TI)

- **Fluxo em BPMN 2.0** com [`bpmn-js`](https://bpmn.io): cada raia é uma **função**, com etapas de tarefa, aprovação, automação, decisão, início, fim e "iniciar processo".
- **Prazos em dias úteis**, com seta de **prazo vencido** (escalonamento) e de **reprovado** (devolver para correção).
- **Formulário** com abas, blocos e componentes arrastáveis, pré-visualização ao vivo e montagem direto na pré-visualização.
- **Objeto de banco de dados:** lista, texto, número ou botão alimentado por procedure, view, tabela ou função liberada no catálogo, com parâmetros de entrada e saída e filtros.
- **Exportar dados:** em que tabela e coluna vai cada dado do pedido.
- **Verificação ao publicar:** responsáveis, regras, parâmetros obrigatórios, campos impossíveis de preencher, etapas sem saída e outros.
- **Versões:** numeração 5 → 5.1 → 6 (a parte inteira sobe só quando o fluxo muda), visualização de qualquer versão e restauração como rascunho.

### Administração

- **Protocolos:** suporte a qualquer pedido, com filtros por processo, data e tipo (produção ou teste) e, dentro de cada pedido:
  - alertas;
  - o fluxo em imagem com o caminho percorrido e zoom;
  - o formulário com o valor visto e o valor gravado;
  - as etapas percorridas;
  - cada chamada de procedure, com os parâmetros e o retorno;
  - o histórico.

  O admin também pode cancelar o pedido.
- **Usuários:** acesso (usuário comum ou admin), funções, lojas (subfunção), espelhar outro usuário, remover acesso e apagar usuário.
- **Fontes de dados:** o catálogo de procedures, views, tabelas e funções do banco: habilitar, dizer para que serve, ver onde é usado, testar e reler do banco (a decisão fica em `bpm_lite.ProcedureCatalogo`).
- **Fila de atenção:** os pedidos parados porque uma automação deu erro, com o erro, os parâmetros e as tentativas; corrigir os dados que a automação usa, reexecutar (o pedido segue sozinho) ou encerrar.
- **Log de acessos.**

## Arquitetura

```mermaid
flowchart LR
  subgraph Navegador
    UI[React + TypeScript<br/>Workspace · Construtor · Administração]
  end
  subgraph API[API FastAPI]
    R[api/<br/>rotas e permissões]
    C[construtor/<br/>definição, validação, versões]
    F[formularios/<br/>campos, condições, máscaras]
    M[motor/<br/>Python puro]
    CAT[catalogo/<br/>procedures liberadas]
    I[infra/<br/>repositórios, Okta, e-mail]
  end
  DB[(SQL Server<br/>schema bpm_lite + procedures dbo)]
  UI -- /api --> R
  R --> C & F & M
  M -. interfaces injetadas .-> I
  R --> CAT
  CAT -- EXEC / SELECT --> DB
  I -- schema bpm_lite --> DB
```

- **Monólito modular:** as dependências só vão num sentido (`api` → módulos → `motor`).
- **Motor isolado:** o motor nunca importa `infra`. Ele recebe por injeção o repositório, o executor de procedures, o notificador e o relógio, e por isso é testado sem banco.
- **Regras sem `eval`:** condições e regras são uma árvore JSON (`campo`, `op`, `valor`, `e`/`ou`) avaliada por um interpretador próprio, com operadores fixos.
- **Definições como dados:** cada versão de processo guarda a definição em JSON (etapas, transições, formulários e o XML do BPMN). Os dados preenchidos ficam em JSON no pedido.

| Camada | Tecnologia |
| --- | --- |
| API | Python 3.12, FastAPI, Pydantic |
| Banco (MVP) | SQL Server 2022 (schema `bpm_lite`), SQLAlchemy 2, Alembic, pyodbc + ODBC Driver 18; as tabelas também rodam em PostgreSQL para desenvolvimento local |
| Login | Okta via OIDC (Authlib), com os grupos do AD |
| Frontend | React 19, TypeScript, Vite, React Router |
| Interface | Tailwind CSS v4, componentes no padrão shadcn/ui sobre Radix UI, Motion, Lucide, cmdk, sonner |
| Desenho de processos | bpmn-js |
| Hospedagem (MVP) | Windows Server 2022, API e worker como serviços, IIS como proxy reverso |

### Ciclo de vida de um pedido

```mermaid
stateDiagram-v2
  [*] --> Rascunho: abre o formulário
  Rascunho --> EmAndamento: envia
  EmAndamento --> EmAndamento: tarefa / aprovação / regra / automação
  EmAndamento --> Concluido: chega ao Fim
  EmAndamento --> Reprovado: reprovação sem seta de devolução
  EmAndamento --> Cancelado: solicitante, função autorizada ou admin
  EmAndamento --> ErroAutomacao: procedure falha após as retentativas
  Concluido --> [*]
  Reprovado --> [*]
  Cancelado --> [*]
  ErroAutomacao --> [*]
```

## Estrutura do repositório

```text
.
├── backend/
│   ├── app/
│   │   ├── api/          # rotas FastAPI: entrada, saída e permissões
│   │   ├── motor/        # motor de execução (Python puro, sem FastAPI e sem banco)
│   │   ├── construtor/   # definição, BPMN, validação, numeração, mudanças, pacote
│   │   ├── formularios/  # esquema de campos, condições, máscaras e validação
│   │   ├── catalogo/     # catálogo de procedures (simulado no protótipo)
│   │   ├── exportacao/   # comandos de exportação de dados (parametrizados)
│   │   ├── infra/        # repositórios, Okta, e-mail, avisos, persistência local
│   │   └── worker/       # jobs de automação e prazos (MVP)
│   ├── migrations/       # Alembic (schema bpm_lite)
│   ├── tests/            # pytest
│   └── .env.example
├── frontend/
│   └── src/
│       ├── pages/        # telas do Workspace e da Administração
│       ├── construtor/   # modelador BPMN, editor de formulário, publicação
│       ├── formulario/   # campos dinâmicos, condições e máscaras
│       └── components/   # layout, avisos, busca rápida e componentes de interface
├── .github/workflows/    # CI
└── CLAUDE.md             # especificação (fonte única)
```

## Como rodar

### Pré-requisitos

- [Python 3.12](https://www.python.org/) e [uv](https://docs.astral.sh/uv/)
- [Node.js](https://nodejs.org/) LTS com npm
- *(só no MVP)* SQL Server com o [ODBC Driver 18](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server)

### Backend

```bash
cd backend
uv sync
cp .env.example .env          # no protótipo, BPM_AMBIENTE=dev já basta
uv run uvicorn app.main:app --port 8000
```

A API sobe em `http://localhost:8000`, com a documentação interativa em `http://localhost:8000/docs`. Em desenvolvimento ela guarda os dados em `backend/dados/prototipo.pkl` a cada alteração e os relê ao subir. Para voltar aos dados de exemplo, apague esse arquivo.

> [!TIP]
> No Windows, `uvicorn --reload` pode deixar um processo órfão na porta 8000. Prefira reiniciar a API sem `--reload`.

### Banco local (opcional)

O protótipo funciona sem banco. Para desenvolver o schema `bpm_lite` num PostgreSQL local:

```bash
# com um PostgreSQL rodando e o banco criado
cd backend
BPM_DATABASE_URL=postgresql+psycopg://USUARIO:SENHA@localhost:5432/BANCO uv run alembic upgrade head
```

Com `BPM_DATABASE_URL` preenchido, usuários, funções, processos (com versões, rascunhos e homologação) e pedidos (com tarefas, histórico e chamadas de procedure) passam a ficar no banco; avisos, anexos, e-mails, log de acessos e lojas também. Com o banco ligado, o arquivo do protótipo não é mais usado. Para levar esses dados do protótipo para o banco: `uv run python -m app.infra.importar_prototipo`. `BPM_TESTE_PROCESSOS=sqlite` roda a suíte com os processos no banco; com `BPM_TESTE_PROCESSOS=postgres` e `BPM_TESTE_BANCO_URL`, num PostgreSQL.

Em produção o mesmo schema vai para o SQL Server, com as mesmas migrações. No Windows, `backend/scripts/banco-local.ps1` liga e desliga um PostgreSQL instalado em pasta (sem serviço).

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Abra `http://localhost:5173`. O Vite repassa `/api`, `/auth` e `/health` para a API.

### Entrar

Com `BPM_AMBIENTE=dev`, a tela de login tem um **login de desenvolvimento**: basta digitar um login. Os logins em `BPM_DEV_LOGIN_ADMINS` (padrão `admin`) entram como admin e veem a Administração. Os dados de exemplo trazem pessoas fictícias, como `ana.ribeiro` e `bruno.costa`, para testar aprovações e tarefas.

## Configuração

Toda a configuração vem de variáveis de ambiente com o prefixo `BPM_` (ou do `backend/.env`). Veja [`backend/.env.example`](backend/.env.example).

| Variável | Padrão | Para que serve |
| --- | --- | --- |
| `BPM_AMBIENTE` | `dev` | `dev`, `hml` ou `prod`. Fora de `dev`, Okta e `BPM_SESSION_SECRET` são obrigatórios. |
| `BPM_DATABASE_URL` | vazio | Conexão SQLAlchemy com o SQL Server (MVP). |
| `BPM_SESSION_SECRET` | segredo de dev | Assina o cookie de sessão. |
| `BPM_OKTA_ISSUER`, `_CLIENT_ID`, `_CLIENT_SECRET` | vazio | Login pelo Okta (OIDC). |
| `BPM_GRUPO_DEV` | `BPM-DEV` | Grupo do AD que acessa a Administração. |
| `BPM_DEV_LOGIN_HABILITADO` | `true` | Login simulado (só funciona em `dev`). |
| `BPM_DEV_LOGIN_ADMINS` | `["admin"]` | Logins que entram como admin no login simulado. |
| `BPM_ARQUIVO_DADOS` | `dados/prototipo.pkl` | Onde o protótipo guarda os dados (vazio desliga). |
| `BPM_EXPORTACAO_GRAVAR` | `false` | Liga de propósito a gravação da aba "Exportar dados". |
| `BPM_SMTP_SERVIDOR`, `_PORTA`, `_SEGURANCA`, `_USUARIO`, `_SENHA`, `_REMETENTE` | vazio, `587`, `starttls` | Envio de e-mail. Sem servidor, o e-mail só fica registrado ("Simulado"). |
| `BPM_EMAIL_DESVIO` | vazio | Manda **todo** e-mail para uma caixa de teste (use em `dev` e `hml`). |
| `BPM_URL_SISTEMA` | `http://localhost:5173` | Endereço usado no botão "Abrir no BPM lite" dos e-mails. |

> [!WARNING]
> Senhas, segredos do Okta e strings de conexão **nunca** vão para o repositório. O `.env` está no `.gitignore`.

## Ambientes e caminho de um processo até a produção

| Ambiente | Banco | Procedures | Na tela |
| --- | --- | --- | --- |
| Desenvolvimento | de desenvolvimento | simuladas | faixa escura "Desenvolvimento" |
| Homologação | cópia da produção | executadas | faixa âmbar e `[HML]` no título |
| Produção | de produção | executadas | sem faixa |

**O código** vai por pull request → `main` → homologação → tag → produção.

**Os processos** são dados e seguem pelo próprio sistema:

```mermaid
flowchart LR
  A[Rascunho no Construtor] -->|Publicar em homologação| B[Versão em homologação<br/>só admins veem]
  B -->|pelo menos 1 protocolo de teste| C[Pedir publicação em produção<br/>1ª verificação]
  C -->|outro admin aprova<br/>2ª verificação| D[No ar em produção]
  C -->|recusa com motivo| B
```

- Os pedidos feitos na versão em homologação são marcados como **teste**, levam o selo "Teste" e **não aparecem** na tela de produção.
- Em desenvolvimento, o admin pode ativar o **modo Produção** na engrenagem do menu para ver o sistema exatamente como em produção.

## Testes e qualidade

A CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) roda a cada push e pull request:

```bash
# backend
cd backend
uv run ruff check .
uv run ruff format --check .
uv run mypy app tests        # modo strict
uv run pytest
uv run alembic upgrade head --sql > /dev/null                        # SQL Server, sem banco
uv run alembic -x banco=postgresql upgrade head --sql > /dev/null    # PostgreSQL, sem banco

# frontend
cd frontend
npm run build                # tsc + vite
```

- **Motor, regras e formulários:** testes unitários sem banco, cobrindo todos os tipos de etapa e caminhos de regra.
- **API:** testes de ponta a ponta com o `TestClient` do FastAPI cobrindo, por exemplo, homologação e produção com 2 admins, pegar e devolver tarefa, e-mails, exportação e o RHU.01 completo.
- **No MVP:** testes de integração contra um SQL Server 2022 de desenvolvimento e Playwright para os fluxos principais.

Nenhuma fase termina com teste falhando.

## Segurança e regras do banco

> [!CAUTION]
> **Procedures e dados existentes são somente leitura.** O sistema nunca executa `ALTER`, `CREATE`, `DROP`, `UPDATE`, `INSERT`, `DELETE`, `MERGE` ou `TRUNCATE` fora do seu próprio schema `bpm_lite`. A única exceção prevista é a aba "Exportar dados", desligada por padrão e restrita às tabelas e colunas configuradas, com comandos parametrizados.

- **Procedures:** só as **habilitadas no catálogo** são executadas, sempre com parâmetros nomeados e tipados (`EXEC dbo.proc @param = ?`) e com o nome conferido antes de cada chamada. Nunca se monta SQL com texto vindo do usuário.
- **Login de banco:** o sistema usa um login próprio, só com `EXECUTE` nas procedures liberadas e com leitura e escrita no schema `bpm_lite`.
- **Pedidos de teste** nunca executam uma procedure de produção.
- **Automações sem execução duplicada (MVP):** cada uma tem uma chave única (protocolo + etapa + versão) e retentativa só para erros transitórios.
- **Concorrência:** uma decisão dupla (outra aba ou outra pessoa) responde `409`; no MVP, com `rowversion` em pedidos e tarefas.
- **Senhas fora do formulário:** o formulário não coleta senhas, porque elas ficariam gravadas no pedido e no histórico.
- **Administração restrita** a admins: `/api/admin/*` responde `403` para os outros.

## Roteiro

| # | Fase | Situação |
| --- | --- | --- |
| 1 | Fundação: estrutura, migrações, login, layout | ✅ no protótipo (Okta aguardando a infraestrutura) |
| 2 | Catálogo de procedures | ✅ tela Fontes de dados (objetos simulados; leitura do SQL Server no MVP) |
| 3 | Construtor de formulário | ✅ |
| 4 | Construtor de etapas e versões | ✅ |
| 5 | Motor de execução | 🟡 no protótipo, sem fila nem worker |
| 6 | Telas do usuário | ✅ |
| 7 | Relatórios, produção e piloto | ⏳ |

Depois do piloto, os processos migram um por vez, enquanto a plataforma atual continua rodando os que ainda não migraram.

## Contribuindo

1. Leia o [`CLAUDE.md`](CLAUDE.md) antes de mudar qualquer comportamento; quando uma decisão mudar, atualize a seção afetada nele.
2. Crie uma branch a partir da `main` e abra um pull request.
3. Rode as verificações da seção [Testes e qualidade](#testes-e-qualidade) antes de enviar.
4. **O repositório é público:** use só nomes fictícios de pessoas, lojas e procedures. Nada de dados reais, senhas ou nomes de sistemas internos.

---

<div align="center">
<sub>Projeto interno · protótipo em desenvolvimento</sub>
</div>
