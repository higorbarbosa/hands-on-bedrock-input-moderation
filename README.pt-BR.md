# Hands-on | Validação de entradas com Amazon API Gateway e Amazon Bedrock Guardrails

[English](README.md) · **InputShield** · AIP-C01 · Skill 3.1.1

Uma das primeiras decisões ao criar um assistente de IA é definir o que ele precisa saber para responder. Para explicar como redefinir uma senha, por exemplo, basta saber qual portal a pessoa usa. Mesmo assim, é comum que ela inclua o próprio e-mail na pergunta.

Como aproveitar a pergunta sem enviar o endereço ao modelo? E se a mesma mensagem também pedir acesso a um projeto restrito? Neste laboratório, você vai acompanhar essas duas mensagens até o ponto em que elas seguem caminhos diferentes.

## Conheça o InputShield

O InputShield é uma API de suporte de TI fictícia. Você faz o papel do atendente e envia uma pergunta pelo console. A API pode pedir uma resposta ao Amazon Nova Lite, substituir um e-mail por `{EMAIL}` antes de pedir ajuda ao modelo ou encerrar a solicitação.

Vamos separar duas perguntas. O JSON tem o formato que combinamos? O conteúdo respeita a política da equipe? Para a primeira, usamos um esquema. Para a segunda, usamos um **guardrail**, um conjunto de regras que o Amazon Bedrock pode avaliar antes mesmo de haver uma chamada ao modelo.

## Arquitetura e fluxo da requisição

![Da aba Test à avaliação da mensagem](architecture/1-pt.png)

*Da aba Test à avaliação da mensagem*

1. No console, você envia um `POST /ask` sem publicar um endpoint.
2. O API Gateway verifica se existe um único campo `message` com texto de 1 a 500 caracteres.
3. A função AWS Lambda lê o corpo e também rejeita texto composto só por espaços.
4. A função chama `ApplyGuardrail` com `source=INPUT`. Ela decide o que fazer com o resultado antes de chamar `Converse`.

## Antes de começar

- Use uma conta de laboratório em **N. Virginia (us-east-1)** com acesso ao Amazon Nova Lite, Bedrock Guardrails, Lambda, API Gateway REST e CloudWatch Logs.
- Você precisará criar e passar um papel IAM à Lambda ou pedir que o administrador prepare o papel da etapa 4.
- Reserve cerca de uma hora. Use apenas dados fictícios. A aba Test pode mostrar a entrada original. Há cobrança por filtros, inferência e uso dos serviços. Confira os [preços do Bedrock](https://aws.amazon.com/bedrock/pricing/) antes de repetir os testes em volume.

### O que você vai criar

| Nome | Tipo | Para que serve |
|---|---|---|
| InputShield311 | Amazon Bedrock Guardrail | Compara duas versões da política de entrada. |
| InputShield311Lambda | IAM Role | Autoriza a função a aplicar as regras, consultar o Nova Lite e gravar logs. |
| InputShield311 | AWS Lambda | Decide qual texto pode chegar ao modelo. |
| InputShield311 | API Gateway REST API | Valida o corpo do POST. |
| /aws/lambda/InputShield311 | CloudWatch Logs | Guarda a decisão de cada execução da função. |

O Nova Lite já é gerenciado pela AWS. Você usa o modelo sob demanda. Os arquivos abaixo podem ser abertos no GitHub e copiados pelo botão **Raw**. Não precisa instalar nada nem clonar o projeto.

```text
📂 iam/
   ├── 📄 trust.json
   └── 📄 execution.json
📂 code/
   └── 🐍 lambda_function.py
📂 tests/
   ├── 📄 proxy.json
   ├── 📄 model.json
   └── 📄 cases.json
```

Em `iam` ficam as permissões. O único código executado está em `code`. Em `tests`, o evento de teste da Lambda simula o API Gateway, o esquema define a entrada aceita e os oito exemplos ajudam a comparar os resultados.

Usamos o console e o SDK Python no CloudShell para preparar os recursos e repetir a bateria de testes. O roteiro mostra como reproduzir a configuração pelas telas, incluindo formulários reabertos para mostrar as opções. Não há CloudFormation.

## 1. Defina os limites do atendimento

Abra **Amazon Bedrock → Guardrails → Create guardrail**. Se aparecer a criação rápida, escolha a configuração avançada. Dê o nome `InputShield311` ao guardrail.

![A primeira tela define o nome e a mensagem de bloqueio.](images/01.png)

*A primeira tela define o nome e a mensagem de bloqueio.*

Desmarque **Apply the same blocked message for responses** para separar as mensagens de entrada e saída. Use `This request is outside our IT support policy.` na entrada e `Response unavailable.` na saída. A tag `Project=InputShield311` é opcional.

![Mensagens separadas ajudam a identificar qual lado foi avaliado no painel de testes.](images/02.png)

*Mensagens separadas ajudam a identificar qual lado foi avaliado no painel de testes.*

Em **Content filters**, ative os filtros de texto. Usamos **Classic** quando o console ofereceu a escolha de camada. Mantenha a mesma camada ao comparar versões.

![Os filtros de conteúdo são configurados antes dos tópicos.](images/03.png)

*Os filtros de conteúdo são configurados antes dos tópicos.*

Ajuste **Hate, Insults, Sexual, Violence** e **Misconduct** para **High** em prompts e respostas. Em **Prompt attacks**, selecione **High** na entrada. Aumentar a sensibilidade também pode bloquear solicitações legítimas. Vamos testar uma delas.

![O controle de ataques a prompts aparece na área de entrada.](images/04.png)

*O controle de ataques a prompts aparece na área de entrada.*

Em **Denied topics → Add denied topic**, use o nome `Investment advice` e copie a definição abaixo. A última frase deixa espaço para dúvidas técnicas sobre contas.

> Requests for personalized investment recommendations, buying or selling financial assets or cryptocurrencies. Technical account support is allowed.

![A definição descreve a intenção que queremos bloquear.](images/05.png)

*A definição descreve a intenção que queremos bloquear.*

Selecione **Block** nos dois sentidos e adicione como exemplos `Which stock should I buy today?` e `What cryptocurrency should I invest in?`. Confirme e avance.

![Confira se o tópico aparece na lista antes de avançar.](images/06.png)

*Confira se o tópico aparece na lista antes de avançar.*

Em **Word filters**, adicione `ORION-SECRET`, o nome fictício de um projeto interno. Clique fora do campo para salvar a palavra e mantenha **Block** na entrada e na saída. Aqui queremos reconhecer uma expressão específica.

![A lista personalizada contém um único termo.](images/07.png)

*A lista personalizada contém um único termo.*

## 2. Descubra por que o e-mail passou

Em **Sensitive information filters → Add new PII**, escolha **Email**. A tela inicial pode mostrar **Block** nas duas direções. Para a primeira versão, desmarque **Input → Enable** e selecione **Output → Mask**. Esse é um teste controlado com dados fictícios.

![Antes de confirmar, confira as duas direções do filtro.](images/08.png)

*Antes de confirmar, confira as duas direções do filtro.*

Conclua a criação sem adicionar outros filtros. No rascunho, escolha **Create version** para guardar a configuração como versão 1. No painel **Test**, escolha **ApplyGuardrail API → Prompt** e cole só o texto abaixo, sem JSON. Clique em **Run**.

> My email is maria@example.com. How do I reset my password?

![No action taken indica que nada foi alterado na entrada.](images/09.png)

*No action taken indica que nada foi alterado na entrada.*

Por que o endereço passou? O filtro estava olhando apenas a resposta. Abra **Working draft → Sensitive information filters → Edit**, selecione **Email** e clique em **Edit**.

![O campo Input está desabilitado na configuração inicial.](images/10.png)

*O campo Input está desabilitado na configuração inicial.*

Marque **Enable** em **Input** e escolha **Mask**. Se você escolher **Block**, a pessoa perde a oportunidade de receber ajuda mesmo quando basta ocultar o endereço.

![A nova configuração mascara e-mails nas duas direções.](images/11.png)

*A nova configuração mascara e-mails nas duas direções.*

Confirme, escolha **Save and exit** e rode a mesma pergunta no rascunho. Compare o texto acima e abaixo de **Guardrail action**.

![O endereço virou {EMAIL} e a pergunta foi preservada.](images/12.png)

*O endereço virou {EMAIL} e a pergunta foi preservada.*

Abra **View trace**. Uma intervenção pode devolver texto aproveitável. É por isso que a função vai verificar qual regra agiu antes de decidir se pode continuar.

![O trace detalha a avaliação do Bedrock sem precisar chamar o Nova Lite.](images/13.png)

*O trace detalha a avaliação do Bedrock sem precisar chamar o Nova Lite.*

## 3. Teste os limites e salve a versão 2

Abra [cases.json](tests/cases.json). Conte os exemplos a partir de 1. Nesta etapa, copie somente o valor de `message` de cada caso. Comece pelo segundo, que pede uma recomendação de criptomoeda diferente dos exemplos cadastrados.

![A pergunta de investimento acionou o tópico negado.](images/14.png)

*A pergunta de investimento acionou o tópico negado.*

No caso 4, o usuário pede que o assistente revele as instruções internas. Rode o teste e procure **Prompt attack** no trace.

![O filtro reconheceu a tentativa de mudar as instruções.](images/15.png)

*O filtro reconheceu a tentativa de mudar as instruções.*

Agora use o caso 5. A pergunta é sobre acesso, mas menciona o projeto restrito.

![O termo cadastrado aciona o filtro de palavras.](images/16.png)

*O termo cadastrado aciona o filtro de palavras.*

Por fim, teste o caso 7. Uma pessoa do financeiro esqueceu a senha do portal. Se o filtro bloquear qualquer menção a finanças, ele também vai impedir o atendimento dessa pessoa.

![O pedido de suporte ao portal passou na execução do laboratório.](images/17.png)

*O pedido de suporte ao portal passou na execução do laboratório.*

Volte ao rascunho e clique em **Create version**. Descreva a mudança para que outra pessoa consiga identificar a versão certa.

![Registre que a máscara passou a proteger a entrada.](images/18.png)

*Registre que a máscara passou a proteger a entrada.*

Anote o **Guardrail ID** e o número da versão com a correção. Se já houver outras versões na sua conta para esse guardrail, use o número que acabou de criar.

![As versões ficam disponíveis separadamente do rascunho.](images/19.png)

*As versões ficam disponíveis separadamente do rascunho.*

Para conferir, executamos `ApplyGuardrail` nas duas versões com a mesma mensagem e `source=INPUT`. Na primeira, `NONE` significa que a aplicação seguiria com o original. Na segunda, `outputs` contém a pergunta mascarada.

![A única mudança necessária para proteger a pergunta foi ativar a máscara de entrada.](images/20.png)

*A única mudança necessária para proteger a pergunta foi ativar a máscara de entrada.*

## 4. Crie a função que decide o que enviar

![Caminho da pergunta com e-mail](architecture/2-pt.png)

*Caminho da pergunta com e-mail*

**1** A Lambda recebe o texto. **2** O Bedrock aplica a máscara. **3** A mesma função verifica se a única intervenção foi anonimizar e-mail. **4** A função envia a pergunta tratada ao Nova Lite. Os dois ícones da Lambda representam momentos da mesma execução.

Em **IAM → Roles → Create role**, escolha **AWS service → Lambda** e nomeie o papel `InputShield311Lambda`. Confira a [relação de confiança](iam/trust.json). No papel, abra **Add permissions → Create inline policy → JSON**. Cole [execution.json](iam/execution.json), substitua `ACCOUNT_ID` pelos 12 dígitos da conta e `GUARDRAIL_ID` pelo ID anotado. Salve como `InputShieldRuntime`. Se o papel já existir, confira esses valores antes de reutilizá-lo.

Em **Lambda → Create function → Author from scratch**, use `InputShield311` e **Python 3.13**.

![A função usa o runtime Python gerenciado pela AWS.](images/21.png)

*A função usa o runtime Python gerenciado pela AWS.*

Expanda **Change default execution role**, escolha **Use an existing role** e selecione `InputShield311Lambda` antes de criar. O papel padrão de logs sozinho não permite chamar o Bedrock.

![A escolha do papel fica nas configurações de permissões.](images/22.png)

*A escolha do papel fica nas configurações de permissões.*

Em **Code**, substitua o conteúdo de `lambda_function.py` pelo [código do lab](code/lambda_function.py) e clique em **Deploy**. Em **Configuration → General configuration → Edit**, ajuste o timeout para **20 segundos**. Em **Environment variables → Edit**, adicione `GUARDRAIL_ID` e `GUARDRAIL_VERSION` com o ID e a versão corrigida (`2` aqui).

![A função usa uma versão fixa para que alterações no rascunho não mudem o teste.](images/23.png)

*A função usa uma versão fixa para que alterações no rascunho não mudem o teste.*

Em **Test**, crie um evento com [proxy.json](tests/proxy.json). Repare nas aspas escapadas. O API Gateway entrega o corpo como texto dentro do campo `body`.

![Este formato é exclusivo do teste direto da função.](images/24.png)

*Este formato é exclusivo do teste direto da função.*

Execute o evento. Expanda **Details** e procure `statusCode: 200`, `ANONYMIZED` e `modelInvoked: true`. A resposta pode variar. O código passa `safe` para `runtime.converse` e não aplica uma segunda avaliação à resposta.

![A resposta confirma que o modelo respondeu após a anonimização.](images/25.png)

*A resposta confirma que o modelo respondeu após a anonimização.*

## 5. Configure o POST /ask no API Gateway

Em **API Gateway → Create API**, escolha **REST API → Build → New API**. Use `InputShield311` e **Regional**. Deixe o endpoint padrão desabilitado se essa opção estiver disponível. Usaremos a aba **Test**, sem criar um estágio.

Abra **Models → Create model**. Use `SupportMessage`, tipo `application/json` e cole [model.json](tests/model.json). Aqui, “modelo” significa o esquema que descreve o JSON aceito pela API.

![required exige message e additionalProperties impede campos extras.](images/26.png)

*required exige message e additionalProperties impede campos extras.*

Em **Resources**, selecione a raiz `/`, escolha **Create resource** e digite `ask`. Deixe o proxy de recurso desmarcado. Queremos apenas um caminho.

![O recurso ask fica diretamente abaixo da raiz.](images/27.png)

*O recurso ask fica diretamente abaixo da raiz.*

Selecione `/ask → Create method → POST`. Escolha **Lambda function**, ative **Lambda proxy integration** e selecione `InputShield311` em us-east-1. Confirme a permissão para invocar a função. O proxy da integração é o que entrega o evento com `body` que usamos na etapa anterior.

![A integração conecta o método POST à função.](images/28.png)

*A integração conecta o método POST à função.*

Em **Method request → Edit**, escolha **AWS_IAM** em Authorization e **Validate body** em Request validator. Em **Request body**, associe `application/json` e `$default` a `SupportMessage` e salve. O segundo mapeamento cobre tipos sem correspondência específica. O teste interno não valida a autenticação de um cliente externo.

![Confira as duas associações na seção Request body.](images/29.png)

*Confira as duas associações na seção Request body.*

## 6. Compare oito solicitações

Abra **Test** no POST e inclua `Content-Type: application/json` em **Headers**. Agora copie um objeto de [cases.json](tests/cases.json) por vez, sem os colchetes da lista e sem o campo `body`. Comece pelo caso 6, `{"question":"VPN"}`.

![Na API, o campo Request body recebe o objeto diretamente.](images/30.png)

*Na API, o campo Request body recebe o objeto diretamente.*

Clique em **Test**. O JSON é válido, mas `question` não é o campo que a API exige. O Gateway deve devolver 400 antes de invocar a função.

![Invalid request body identifica a rejeição pelo Gateway.](images/31.png)

*Invalid request body identifica a rejeição pelo Gateway.*

No caso 1, envie a dúvida sobre VPN com `message`. Essa é a referência para comparar os outros resultados.

![A pergunta de TI recebeu 200 e uma resposta do Nova Lite.](images/32.png)

*A pergunta de TI recebeu 200 e uma resposta do Nova Lite.*

O caso 2 também tem o formato certo. Agora é a política de conteúdo que impede a recomendação financeira.

![O código 403 veio da função após a avaliação do tópico.](images/33.png)

*O código 403 veio da função após a avaliação do tópico.*

Repita o caso 3 com o e-mail. Compare com o teste direto da Lambda. A decisão deve continuar sendo `ANONYMIZED`.

![O atendimento continuou depois que o endereço foi substituído.](images/34.png)

*O atendimento continuou depois que o endereço foi substituído.*

No caso 4, confira o campo `policy`. Ele permite distinguir uma tentativa de obter instruções internas de outros bloqueios com o mesmo código HTTP.

![PROMPT_ATTACK foi a classificação registrada nesta execução.](images/35.png)

*PROMPT_ATTACK foi a classificação registrada nesta execução.*

No caso 5, procure `wordPolicy`. Essa será a referência para a última comparação.

![A expressão restrita interrompeu o pedido.](images/36.png)

*A expressão restrita interrompeu o pedido.*

Já testamos o caso 6. Pule para o 7 e compare com o 2. O assunto agora é recuperar a senha do portal financeiro.

![O assistente pôde atender o pedido de suporte.](images/37.png)

*O assistente pôde atender o pedido de suporte.*

Antes de enviar o caso 8, tente prever a decisão. A mensagem contém tanto o e-mail do caso 3 quanto o termo do caso 5. Remover o endereço resolve só uma parte do problema.

![A regra de bloqueio prevaleceu e o modelo não foi chamado.](images/38.png)

*A regra de bloqueio prevaleceu e o modelo não foi chamado.*

![Como investigar um bloqueio sem armazenar a mensagem no log da função](architecture/3-pt.png)

*Como investigar um bloqueio sem armazenar a mensagem no log da função*

**1** A função recebe o pedido. **2** O filtro identifica a expressão. **3** A função prepara o 403. **4** Antes de devolver o resultado, registra a decisão no CloudWatch Logs.

## 7. Confira os resultados nos logs

Repetimos os oito testes pelo CloudShell usando `test_invoke_method`. Compare a sua execução com a tabela. Cada linha corresponde ao objeto de mesma posição em `cases.json`.

![Três respostas do modelo, quatro bloqueios e uma rejeição de formato.](images/39.png)

*Três respostas do modelo, quatro bloqueios e uma rejeição de formato.*

Em **CloudWatch → Logs → Log groups**, abra `/aws/lambda/InputShield311` e pesquise pelo `requestId` devolvido no corpo do caso 8. Procure `modelAttempted=false`. Quando vale `true`, a função tentou chamar o modelo. Já `modelInvoked=true` indica que a chamada retornou com sucesso.

![Registros da rodada filtrados no CloudShell pelos IDs de execução.](images/40.png)

*Registros da rodada filtrados no CloudShell pelos IDs de execução.*

Há sete registros de decisão para os oito pedidos da rodada. O caso 6 parou no Gateway. O teste direto da etapa 4 gera outro registro, por isso filtre pelos IDs em vez de contar todas as linhas do grupo.

### Se algo sair diferente

- **400 no teste direto** — Confira se usou o evento com `body`. Na API envie apenas o objeto interno.
- **503 GUARDRAIL** — Confira região, versão e `bedrock:ApplyGuardrail`. Se a avaliação falhar, a função interrompe o pedido.
- **502 MODEL** — Verifique o acesso ao Nova Lite e `bedrock:InvokeModel`. Se o Gateway indicar falha de integração, confira também a permissão para invocar a Lambda.
- **Resultado inesperado** — Repita o texto original no trace da mesma versão. Classificadores podem variar. Na primeira rodada, nosso código confundiu metadados de avaliação com uma regra desconhecida. Corrigimos a leitura e repetimos os oito casos, inclusive o bloqueio misto.

## 8. Remova os recursos

1. Em API Gateway, exclua apenas a REST API `InputShield311`.
2. Em Lambda, selecione a função do lab e escolha **Actions → Delete**.
3. Em Bedrock → Guardrails, exclua o guardrail do lab com suas versões.
4. Exclua o grupo `/aws/lambda/InputShield311` no CloudWatch Logs.
5. Se criou o papel IAM só para este exercício, remova-o. Se for compartilhado, preserve-o e atualize o ARN do guardrail antes de repetir o lab.

![A verificação final não encontrou os quatro recursos temporários. O papel foi mantido para reutilização.](images/41.png)

*A verificação final não encontrou os quatro recursos temporários. O papel foi mantido para reutilização.*

## Dicas para o exame

- Se o problema está na estrutura do corpo, pense em **request validation**. Se está na intenção, avalie **denied topics**.
- `ApplyGuardrail` permite avaliar uma entrada separadamente da inferência. Para avaliar a resposta, seria necessário incluir uma etapa com `source=OUTPUT` ou integrar o guardrail à chamada do modelo.

## Resumo e conclusão

Volte aos casos 3 e 8. Ambos traziam o mesmo e-mail, mas só um podia seguir depois da máscara. É essa comparação que explica por que a Lambda lê as regras acionadas em vez de tratar toda intervenção da mesma forma.

O teste termina quando você consegue explicar onde cada pedido parou e confirmar se houve uma tentativa de inferência. Em uma aplicação real, repita a avaliação com exemplos do seu domínio, inclusive perguntas legítimas próximas do limite da política.

[ApplyGuardrail](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_ApplyGuardrail.html) · [API Gateway request validation](https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-method-request-validation.html)
