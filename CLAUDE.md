# DailyFit — contexto do projeto

Projeto em grupo da faculdade de ADS. App web de alimentação/rotina: o usuário cria conta,
responde um formulário inicial (3 etapas), registra refeições (dentro/fora da dieta) e vê um resumo.

- Repositório: github.com/eumatheussantiago/Dailyfit-api (branch principal: master)
- Telas originais do grupo: github.com/ME-Bastos/DailyFit
- Site publicado: https://dailyfit-037t.onrender.com  (API documentada em /docs)

## Stack
- Back-end: Python 3.12, FastAPI, SQLAlchemy 2, Jinja2 (templates), Uvicorn
- Banco: SQLite local (dailyfit.db, criado sozinho) | PostgreSQL no Supabase em produção (driver psycopg 3)
- Front-end: HTML + CSS + JavaScript puro (sem framework)
- Deploy: Render, plano grátis, configurado em render.yaml. Todo push na master publica sozinho (2-3 min)
  O plano grátis dorme após 15 min sem visitas e o Supabase grátis PAUSA o banco após ~7 dias sem
  uso do banco (aconteceu em dez/2026: site no ar, login com "Algo deu errado"). Por isso a tarefa
  .github/workflows/manter-acordado.yml (10 min) visita /saude (GET/HEAD, lê a tabela usuarios;
  503 se o banco cair, e o GitHub avisa por e-mail). O UptimeRobot (do dono) deve apontar para /saude
  também. Uma etapa semanal da mesma tarefa reativa ela pela API (o GitHub desliga tarefas
  agendadas após 60 dias sem commits). Banco fora do ar em qualquer rota = 503 "O banco de dados está fora do ar..." (main.py).
  Se o Supabase pausar mesmo assim: painel do Supabase > projeto "Daily Fit App" > Restore.
- Testes: pytest (tests/: test_api, test_saude, test_seguranca, test_robustez) — 48 testes, todos devem passar
- IA: Claude Haiku 5.5 (SDK oficial `anthropic`) para as dicas da tela Objetivos (ia.py)

## Estrutura
main.py        app FastAPI, middleware de cabeçalhos de segurança, cria tabelas ao iniciar
database.py    conexão; DATABASE_URL por variável de ambiente; criar_tabelas() adiciona colunas/índices
               novos em bancos existentes e liga RLS no Postgres; agora_utc() para datas
saude.py       IMC e faixa da OMS, peso saudável, gasto calórico (Mifflin-St Jeor), água e prazo
               até a meta; GET/PUT /perfil devolvem esses números em "indicadores"
ia.py          dicas com IA (Claude Haiku 5.5): regras do prompt, chamada e erros amigáveis
               (ErroDicas); chave em ANTHROPIC_API_KEY (só no Render), sem ela as dicas ficam desligadas
seguranca.py   hash de senha (PBKDF2-SHA256), tokens assinados (HMAC, 30 dias) com carimbo da senha
               (trocar a senha derruba as sessões antigas), exigir_dono() (confere o usuário no banco),
               travas em memória: login e recuperação por e-mail+IP (10 em 15 min), por e-mail (50) e
               por IP (300), cadastro 30 por IP em 15 min; pedidos acima de 64 KB recusados (main.py); ip_do_cliente() usa o ÚLTIMO X-Forwarded-For (proxy do
               Render); SECRET_KEY obrigatória fora do SQLite
models/        usuarios (consentimento_ia_em, codigo_recuperacao_hash), perfis (formulário inicial),
               refeicoes (índice usuario_id + data_hora), dicas (gerações da IA, reserva "" / "erro"),
               geracoes_ia (uma linha por tentativa, sem usuário: o limite do site não zera ao apagar conta)
schemas/       validação Pydantic; perfil: 18+ anos, altura 50–250 cm, peso ≥ 20 kg, meta coerente com o
               objetivo (emagrecer = menor, ganhar massa = maior), mensagens em português
routes/        pagina.py (páginas), usuarios.py (cadastro, login, recuperar-senha, codigo-recuperacao),
               perfil.py, refeicoes.py, resumo.py, dicas.py (GET/POST das dicas com IA)
scripts/       criar_conta_demo.py (conta com uma semana de dados para a apresentação)
docs/          roteiro-apresentacao.md
templates/     index, cadastro, login, formulario (do grupo)
               base_app (cabeçalho, style.css + app.css e app.js) > base_logado (molde das telas
               depois do login: abas Painel/Refeições/Objetivos/Progresso, "Olá" e botão Sair)
               painel, refeicoes, objetivos, progresso (telas depois do login)
               recuperar-senha, codigo-recuperacao (recuperação de senha, sem login)
               privacidade, termos (política de privacidade e termos de uso, LGPD)
static/js/     app.js (função api() que envia o token, obterUsuario(), salvarUsuario(), sair(),
               exigirLogin(), buscarPerfil() (null só no 404), TIPOS_REFEICAO/tipoDaRefeicao()
               (café, almoço, lanche, jantar: nome sem acento contém a chave; vale a que aparece
               primeiro, "Café da tarde" é lanche), datas no fuso local (meiaNoite, diasAtras, chaveDia),
               refeicoesPorDia(), diasSeguidos(), plural(), criarItemRefeicao())
               cadastro.js, login.js, formulario.js, script.js (do grupo)
               painel.js (cartão "Hoje" da landing com dados reais: % do dia, plano pelos horários
               do formulário, dias seguidos, semana e objetivo), refeicoes.js (atalhos de nome, adicionar/
               editar/excluir, histórico por dia; /refeicoes?nome=X já preenche o nome),
               progresso.js (7 dias × 7 anteriores, dias seguidos, gráfico de 14 dias, total),
               objetivos.js (objetivo e meta de peso, números de saúde, dicas com IA, segurança da conta),
               recuperar-senha.js, codigo-recuperacao.js
static/css/    style.css (do grupo) + app.css (só as 4 telas depois do login)
iniciar.bat    roda o app no Windows com dois cliques

## Autenticação
- Recuperação de senha SEM e-mail: o cadastro devolve "codigo_recuperacao" (XXXX-XXXX-XXXX), que a
  tela /codigo-recuperacao mostra UMA vez (passa pelo sessionStorage e é apagado; nunca fica salvo
  junto com o login). /recuperar-senha troca a senha com e-mail + código (mesma trava de tentativas
  do login) e devolve um código novo (cada um vale uma vez). Logado, POST /usuarios/{id}/codigo-recuperacao
  gera outro (botão em Objetivos). Gerar código novo e DELETE /usuarios/{id} pedem {"senha": ...} (senha
  errada = 400, nunca 401, que faria o site sair da conta): só o token não toma nem apaga a conta. O banco guarda só o SHA-256 do código (aleatório, ~59 bits).
- POST /usuarios (cadastro) e POST /usuarios/login devolvem { id, nome, email, perfil_preenchido, token }
- Todas as rotas /usuarios/{id}/... exigem "Authorization: Bearer <token>" do PRÓPRIO usuário
  (401 sem login/token inválido, 403 para outro usuário). Não existe rota que liste usuários.
- No front, use sempre a função api() de static/js/app.js: ela já envia o token e, se der 401,
  manda de volta para o login.
- Telas depois do login: estenda templates/base_logado.html e comece o script com
  `const usuario = exigirLogin();` (sem login, volta para /login). Nunca peça "ID do usuário" na tela.
- Datas são salvas em UTC e devolvidas com "Z"; o navegador converte para o horário local.
- POST/PUT de refeição aceitam "data_hora" opcional (com fuso; até 5 min no futuro e no máximo
  30 dias atrás). Sem ele: ao criar vale a hora do registro; ao editar mantém a que estava.
  A tela Refeições tem o campo "Quando?" e só manda o horário na edição se ele mudou.

## Regras do grupo (obrigatórias)
- NÃO alterar o visual de: templates/index.html, cadastro.html, login.html, formulario.html,
  static/css/style.css, static/js/script.js. Mudanças de visual são feitas no repositório
  ME-Bastos/DailyFit e copiadas para cá.
- Cores apenas pelas variáveis do :root do style.css (--laranja-principal, --verde-escuro,
  --verde-claro, --amarelo, --amarelo-hover, --fundo, --fundo-verde, --branco, --texto,
  --texto-secundario, --borda, --sombra, --radius). Nunca cor fixa (#hex/rgba) em arquivos novos.
- Telas logadas (app.css): texto laranja usa --laranja-texto (definida no .app-body com color-mix de
  --laranja-principal e --texto, 4,7:1 no fundo mais escuro); botão laranja leva texto --texto.
  O --laranja-principal puro fica só para fundo, borda e gráfico (2,4:1 como texto não passa).
- Nunca colocar senhas, DATABASE_URL, SECRET_KEY ou ANTHROPIC_API_KEY no código/commits (ficam só no Render).
- Dicas com IA (routes/dicas.py): para a IA vão só formulário, números de saude.py e resumo dos
  últimos 7 dias, nunca nome/e-mail (dados de saúde são sensíveis pela LGPD); gerar exige
  {"consentimento": true} (caixa marcada na tela; a data do 1º aceite fica em
  usuarios.consentimento_ia_em) e 18 anos ou mais. Cada tentativa grava uma reserva ANTES de
  chamar a IA (libera a conexão do banco durante a chamada e conta tentativas, não só sucessos):
  1 geração por pessoa a cada 20 h, 3 falhas por dia e DICAS_LIMITE_DIA (padrão 200) no site. Nos testes a IA
  é trocada por uma função falsa (monkeypatch em ia.gerar_dicas): o pytest nunca gasta nada.
- Sempre trabalhar em branch separada e abrir pull request. Não fazer merge sem aprovação.
- Explicar tudo em português simples, como para um leigo.

## Como rodar e testar
pip install -r requirements.txt
uvicorn main:app --reload        -> http://127.0.0.1:8000
pytest                           -> esperado: 48 passed

## Estado atual (04/11/2026)
- Publicado: cadastro/login com token, formulário inicial, as 4 telas depois do login refeitas a partir
  da promessa da landing (Painel "Hoje", Refeições com horário opcional, Objetivos com números de
  saúde e dicas com IA, Progresso), recuperação de senha por código, contraste conferido nas telas
  logadas, auditoria de segurança aplicada (sessões, travas, CSP/HSTS, apagar conta), política de
  privacidade (/privacidade), termos de uso (/termos) e roteiro da apresentação (docs/).
- Dias e semana são contados no horário do navegador, a partir da lista de refeições.
  Para andar entre dias use diasAtras()/chaveDia() (partem do meio-dia; nunca setDate() direto
  numa meia-noite, que não existe onde o horário de verão começa à meia-noite).
- Dicas com IA só funcionam com ANTHROPIC_API_KEY no Render.

## Pendências
- Fora do código: ANTHROPIC_API_KEY no Render (liga as dicas); o grupo linkar /termos e /privacidade
  no checkbox do cadastro e no rodapé da tela de início e corrigir o contraste do laranja no style.css
  (recado no fim de docs/roteiro-apresentacao.md).
- Opcional: paginar GET /refeicoes (hoje devolve tudo; Painel/Progresso precisam do histórico para os recordes).
