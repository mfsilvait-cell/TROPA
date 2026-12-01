# TROPA — MVP

## Execução local (dois terminais)
1. Python 3.11+ e Node.js 22+.
2. No terminal backend: `cd backend`, `python -m venv .venv`, ative o ambiente (`.venv\Scripts\activate` no Windows ou `source .venv/bin/activate` no Linux), `pip install -r requirements.txt`.
3. PowerShell: `$env:COOKIE_SECURE="false"`; Linux: `export COOKIE_SECURE=false`. Execute `uvicorn main:app --host 127.0.0.1 --port 8000`.
4. No outro terminal: `cd frontend`, `npm install`, `npm run dev`. Abra exatamente http://localhost:5173.

Cadastro com senha de pelo menos 12 caracteres. Modo demonstração sem persistência. Gestão e meta mensal persistem por usuário autenticado. Resultado de caixa não equivale ao lucro contábil; registre todos os custos. Outros módulos são prévias sem serviços externos ativos.

## Produção
Compile com `npm run build`, copie `frontend/dist` para `backend/static`, configure APP_ORIGIN para a origem HTTPS pública, COOKIE_SECURE=true, DB_PATH para volume privado. Execute atrás de proxy TLS. Não exponha o servidor de desenvolvimento. Antes de publicar: revisão de segurança, limites globais e por IP no proxy, proteção contra abuso de cadastro, verificação de e-mail, recuperação de senha, MFA para administradores, gestão de permissões, backups testados, migrações PostgreSQL, monitoramento, LGPD, auditoria, testes de integração e dependências com lockfile. Não há cobrança, administração, integração Zello, vídeo, loja ou catálogo real implementados. Não use dados reais até homologação. Não há PWA instalável nesta versão.

## Deploy Railway
Crie um serviço a partir do repositório GitHub privado com Dockerfile na raiz. Adicione volume persistente em /data. Configure DB_PATH=/data/tropa.db, COOKIE_SECURE=true e APP_ORIGIN=https://seu-dominio (sem barra final). Gere domínio público em Networking. O servidor usa PORT automaticamente. Use uma réplica enquanto utilizar SQLite. Confirme que o volume permite escrita pelo UID 10001; caso contrário ajuste as permissões do volume antes de usar. Não publique dados reais antes de homologação de segurança, backups e recuperação de conta. O build Docker não foi executado neste ambiente.

## V2
Despesas fixas: orçamento recorrente, separado do caixa realizado. Ranking mensal voluntário com valores autodeclarados, sem prêmio automático. Store: catálogo demonstrativo sem checkout. Para Render mantenha DB_PATH=/tmp/tropa.db, COOKIE_SECURE=true e APP_ORIGIN com o domínio HTTPS real. Dados em /tmp são descartáveis.
