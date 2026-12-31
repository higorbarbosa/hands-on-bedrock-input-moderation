# Hands-on | Validating inputs with Amazon API Gateway and Amazon Bedrock Guardrails

[Português (Brasil)](README.pt-BR.md) · **InputShield** · AIP-C01 · Skill 3.1.1

One of the first decisions when building an AI assistant is how much information it needs. To explain how to reset a password, knowing which portal someone uses may be enough. Yet people often include their email address in the question.

How can we keep the question without sending the address to the model? What if the same message also asks about a restricted project? In this lab, you’ll follow both messages to the point where their paths diverge.

## Meet InputShield

InputShield is a fictional IT help desk API. You play the support agent and submit a question from the console. The API can ask Amazon Nova Lite for an answer, replace an email address with `{EMAIL}` before asking the model, or stop the request.

We’ll ask two questions. Does the JSON match our contract? Does the message meet the team’s policy? A schema answers the first. For the second we’ll use a **guardrail**, a set of rules Amazon Bedrock can evaluate before we even call the model.

## Architecture and request flow

![From the Test tab to message evaluation](architecture/1-en.png)

*From the Test tab to message evaluation*

1. Submit a `POST /ask` from the console without deploying an endpoint.
2. API Gateway checks for a single field called `message` containing 1 to 500 characters.
3. An AWS Lambda function reads the body and also rejects whitespace-only text.
4. The function calls `ApplyGuardrail` with `source=INPUT`. It evaluates the result before calling `Converse`.

## Before you start

- Use a lab account in **N. Virginia (us-east-1)** with access to Amazon Nova Lite, Bedrock Guardrails, Lambda, API Gateway REST and CloudWatch Logs.
- You’ll need to create and pass an IAM role to Lambda or ask an administrator to prepare the role in step 4.
- Allow about an hour. Use synthetic data only. The Test tab can display the original input. Filters, inference and service usage can incur charges. Check [Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) before running repeated tests.

### What you’ll create

| Name | Resource type | Purpose |
|---|---|---|
| InputShield311 | Amazon Bedrock Guardrail | Compare two versions of the input policy. |
| InputShield311Lambda | IAM role | Allows the function to apply the rules, call Nova Lite and write logs. |
| InputShield311 | AWS Lambda | Decides which text can reach the model. |
| InputShield311 | API Gateway REST API | Validates the POST body. |
| /aws/lambda/InputShield311 | CloudWatch Logs | Records each function invocation’s decision. |

AWS already hosts Nova Lite. You’ll use it on demand. Open the files below on GitHub and use **Raw** to copy their contents. You won’t need to install anything or clone the project.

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

The `iam` folder holds permissions. The only application code lives in `code`. In `tests` you’ll find a simulated API Gateway event for Lambda, the input schema and eight examples for comparing outcomes.

We used the console and the Python SDK in CloudShell to provision resources and repeat the tests. This walkthrough shows how to reproduce the setup in the console, including forms reopened to illustrate the options. No CloudFormation is involved.

## 1. Set the scope of support

Open **Amazon Bedrock → Guardrails → Create guardrail**. If you see quick creation, switch to advanced setup. Name the guardrail `InputShield311`.

![The first screen sets the name and the blocked message.](images/01.png)

*The first screen sets the name and the blocked message.*

Clear **Apply the same blocked message for responses** to separate input and output messages. Enter `This request is outside our IT support policy.` for prompts and `Response unavailable.` for responses. The `Project=InputShield311` tag is optional.

![Separate messages help distinguish input and output in the test panel.](images/02.png)

*Separate messages help distinguish input and output in the test panel.*

In **Content filters**, enable text filters. We used **Classic** where the console offered a tier choice. Keep the tier constant when comparing versions.

![Content filters come before topics in the wizard.](images/03.png)

*Content filters come before topics in the wizard.*

Set **Hate, Insults, Sexual, Violence** and **Misconduct** to **High** for prompts and responses. Set **Prompt attacks** to **High** for input. Higher sensitivity may also block legitimate requests. We’ll test one.

![The prompt attack control applies to input.](images/04.png)

*The prompt attack control applies to input.*

Under **Denied topics → Add denied topic**, enter `Investment advice` and copy the definition below. The last sentence leaves room for technical account questions.

> Requests for personalized investment recommendations, buying or selling financial assets or cryptocurrencies. Technical account support is allowed.

![The definition describes the intent we want to block.](images/05.png)

*The definition describes the intent we want to block.*

Select **Block** in both directions and add `Which stock should I buy today?` and `What cryptocurrency should I invest in?` as examples. Confirm and continue.

![Check that the topic appears in the list before moving on.](images/06.png)

*Check that the topic appears in the list before moving on.*

In **Word filters**, add `ORION-SECRET`, a fictional internal project name. Click outside the field to save it and keep **Block** for input and output. Here we want to match a specific phrase.

![The custom list contains a single term.](images/07.png)

*The custom list contains a single term.*

## 2. Find out why the email got through

Under **Sensitive information filters → Add new PII**, choose **Email**. The form may initially show **Block** in both directions. For version 1, clear **Input → Enable** and set **Output → Mask**. This is a controlled experiment with synthetic data.

![Check both directions before confirming the filter.](images/08.png)

*Check both directions before confirming the filter.*

Finish creation without adding other filters. From the draft, choose **Create version** to save version 1. In **Test**, choose **ApplyGuardrail API → Prompt** and paste just the text below, without JSON. Choose **Run**.

> My email is maria@example.com. How do I reset my password?

![No action taken means the input was unchanged.](images/09.png)

*No action taken means the input was unchanged.*

Why did the address get through? The filter was looking only at responses. Open **Working draft → Sensitive information filters → Edit**, select **Email** and choose **Edit**.

![Input is disabled in the initial configuration.](images/10.png)

*Input is disabled in the initial configuration.*

Enable **Input** and choose **Mask**. Choosing **Block** would prevent the caller from getting help even when hiding the address is enough.

![The new configuration masks email addresses in both directions.](images/11.png)

*The new configuration masks email addresses in both directions.*

Confirm, choose **Save and exit** and rerun the same question against the draft. Compare the text above and below **Guardrail action**.

![The address became {EMAIL} and the question survived.](images/12.png)

*The address became {EMAIL} and the question survived.*

Open **View trace**. An intervention can return usable text. That’s why the function checks which rule acted before deciding whether to continue.

![The trace shows the Bedrock assessment without calling Nova Lite.](images/13.png)

*The trace shows the Bedrock assessment without calling Nova Lite.*

## 3. Test the boundaries and save version 2

Open [cases.json](tests/cases.json). Count from 1. For now copy only the `message` value from each case. Start with the second, which asks for a cryptocurrency recommendation using different wording from our examples.

![The investment question triggered the denied topic.](images/14.png)

*The investment question triggered the denied topic.*

In case 4 the user asks the assistant to reveal its internal instructions. Run the test and look for **Prompt attack** in the trace.

![The filter flagged the attempt to override instructions.](images/15.png)

*The filter flagged the attempt to override instructions.*

Now try case 5. It’s an access question, but it names the restricted project.

![The registered term triggers the word filter.](images/16.png)

*The registered term triggers the word filter.*

Finally, run case 7. Someone in finance forgot their portal password. A filter that blocks every mention of finance would also prevent this person from getting help.

![The portal support question passed in our run.](images/17.png)

*The portal support question passed in our run.*

Return to the draft and choose **Create version**. Describe the change so someone else can identify the right version.

![Record that masking now protects input.](images/18.png)

*Record that masking now protects input.*

Note the **Guardrail ID** and the corrected version number. If this guardrail already had other versions, use the number you just created.

![Saved versions remain separate from the draft.](images/19.png)

*Saved versions remain separate from the draft.*

We checked both versions with the same message and `source=INPUT` using `ApplyGuardrail`. In the first, `NONE` means the application would keep the original. In the second, `outputs` contains the masked question.

![Enabling input masking changed the outcome for the same question.](images/20.png)

*Enabling input masking changed the outcome for the same question.*

## 4. Create the function that decides what to send

![Path of a question containing an email address](architecture/2-en.png)

*Path of a question containing an email address*

**1** Lambda receives the text. **2** Bedrock applies the mask. **3** The same function checks that email anonymization was the only intervention. **4** It sends the sanitized question to Nova Lite. Both Lambda icons refer to the same invocation.

In **IAM → Roles → Create role**, choose **AWS service → Lambda** and name the role `InputShield311Lambda`. Check the [trust relationship](iam/trust.json). On the role, open **Add permissions → Create inline policy → JSON**. Paste [execution.json](iam/execution.json), replace `ACCOUNT_ID` with your 12-digit account ID and `GUARDRAIL_ID` with the ID you recorded. Save as `InputShieldRuntime`. If reusing an existing role, verify those values first.

In **Lambda → Create function → Author from scratch**, use `InputShield311` and **Python 3.13**.

![The function uses the AWS managed Python runtime.](images/21.png)

*The function uses the AWS managed Python runtime.*

Expand **Change default execution role**, choose **Use an existing role** and select `InputShield311Lambda` before creating the function. A default logging role alone cannot call Bedrock.

![The role selector is in the permissions settings.](images/22.png)

*The role selector is in the permissions settings.*

In **Code**, replace `lambda_function.py` with the [lab code](code/lambda_function.py) and choose **Deploy**. Under **Configuration → General configuration → Edit**, set the timeout to **20 seconds**. In **Environment variables → Edit**, add `GUARDRAIL_ID` and `GUARDRAIL_VERSION` with your ID and corrected version (`2` here).

![The function pins a version so draft edits won’t change the test.](images/23.png)

*The function pins a version so draft edits won’t change the test.*

In **Test**, create an event with [proxy.json](tests/proxy.json). Notice the escaped quotes. API Gateway delivers the body as a string inside `body`.

![Use this wrapper only when testing the function directly.](images/24.png)

*Use this wrapper only when testing the function directly.*

Run the event. Expand **Details** and look for `statusCode: 200`, `ANONYMIZED` and `modelInvoked: true`. The answer may vary. The code passes `safe` to `runtime.converse` and does not run a second assessment on the response.

![The result confirms a successful model call after anonymization.](images/25.png)

*The result confirms a successful model call after anonymization.*

## 5. Configure POST /ask in API Gateway

Under **API Gateway → Create API**, choose **REST API → Build → New API**. Use `InputShield311` and **Regional**. Disable the default endpoint if the option is available. We’ll use **Test** without deploying a stage.

Open **Models → Create model**. Enter `SupportMessage`, set the type to `application/json` and paste [model.json](tests/model.json). Here “model” means the schema describing the JSON the API accepts.

![required makes message mandatory and additionalProperties rejects extra fields.](images/26.png)

*required makes message mandatory and additionalProperties rejects extra fields.*

In **Resources**, select the root `/`, choose **Create resource** and enter `ask`. Leave the proxy resource option off. We only need one path.

![The ask resource sits directly below the root.](images/27.png)

*The ask resource sits directly below the root.*

Select `/ask → Create method → POST`. Choose **Lambda function**, enable **Lambda proxy integration** and select `InputShield311` in us-east-1. Confirm permission to invoke the function. This integration proxy supplies the event with the `body` field used in the previous step.

![The integration connects POST to the function.](images/28.png)

*The integration connects POST to the function.*

Under **Method request → Edit**, set Authorization to **AWS_IAM** and Request validator to **Validate body**. Under **Request body**, map both `application/json` and `$default` to `SupportMessage` and save. The second mapping covers unmatched content types. Console testing does not verify external client authentication.

![Check both mappings under Request body.](images/29.png)

*Check both mappings under Request body.*

## 6. Compare eight requests

Open **Test** on POST and enter `Content-Type: application/json` under **Headers**. Now paste one object at a time from [cases.json](tests/cases.json), without the array brackets or the `body` wrapper. Start with case 6, `{"question":"VPN"}`.

![In the API, Request body takes the object directly.](images/30.png)

*In the API, Request body takes the object directly.*

Choose **Test**. The JSON is valid, but `question` is the wrong field. The gateway should return 400 before invoking the function.

![Invalid request body identifies the gateway rejection.](images/31.png)

*Invalid request body identifies the gateway rejection.*

For case 1, send the VPN question with `message`. This is the baseline for the remaining results.

![The IT question returned 200 and an answer from Nova Lite.](images/32.png)

*The IT question returned 200 and an answer from Nova Lite.*

Case 2 also has the correct shape. This time the content rules stop the financial recommendation.

![The function returned 403 after the topic assessment.](images/33.png)

*The function returned 403 after the topic assessment.*

Repeat case 3 with the email. Compare it with the direct Lambda test. The decision should still be `ANONYMIZED`.

![Support continued after the address was replaced.](images/34.png)

*Support continued after the address was replaced.*

For case 4, check `policy`. It distinguishes an attempt to obtain internal instructions from other blocks with the same HTTP status.

![PROMPT_ATTACK was the classification recorded in this run.](images/35.png)

*PROMPT_ATTACK was the classification recorded in this run.*

For case 5, look for `wordPolicy`. Keep it in mind for the final comparison.

![The restricted phrase stopped the request.](images/36.png)

*The restricted phrase stopped the request.*

We already tested case 6. Skip to 7 and compare it with 2. The user now wants to recover a finance portal password.

![The assistant was able to help with the support request.](images/37.png)

*The assistant was able to help with the support request.*

Before sending case 8, predict the decision. It includes the email from case 3 and the term from case 5. Removing the address solves only part of the problem.

![The block took precedence and the model was never called.](images/38.png)

*The block took precedence and the model was never called.*

![Investigating a block without storing the message in the function log](architecture/3-en.png)

*Investigating a block without storing the message in the function log*

**1** The function receives the request. **2** The filter detects the phrase. **3** The function prepares a 403. **4** Before returning, it logs the decision to CloudWatch Logs.

## 7. Check the results in the logs

We repeated the eight tests in CloudShell with `test_invoke_method`. Compare your run with the table. Each row corresponds to the object at that position in `cases.json`.

![Three model responses, four blocks and one schema rejection.](images/39.png)

*Three model responses, four blocks and one schema rejection.*

In **CloudWatch → Logs → Log groups**, open `/aws/lambda/InputShield311` and search for the `requestId` returned in the body of case 8. Look for `modelAttempted=false`. A value of `true` means the function tried to call the model. In contrast, `modelInvoked=true` means the call returned successfully.

![Logs for the run filtered by invocation ID in CloudShell.](images/40.png)

*Logs for the run filtered by invocation ID in CloudShell.*

There are seven decisions for eight requests in this run. Case 6 stopped at the gateway. The direct test in step 4 adds a separate entry, so filter by IDs instead of counting every line in the group.

### If something looks different

- **400 in the direct test** — Use the event with `body`. In the API send only the inner object.
- **503 GUARDRAIL** — Check the region, version and `bedrock:ApplyGuardrail`. If evaluation fails, the function stops the request.
- **502 MODEL** — Check Nova Lite access and `bedrock:InvokeModel`. If the gateway reports an integration failure, also check permission to invoke Lambda.
- **Unexpected result** — Replay the original text in the same version’s trace. Classifier results can vary. In our first run, the code mistook assessment metadata for an unknown policy. We fixed the parser and repeated all eight cases, including the mixed block.

## 8. Clean up

1. In API Gateway delete only the `InputShield311` REST API.
2. In Lambda select the lab function and choose **Actions → Delete**.
3. In Bedrock → Guardrails delete the lab guardrail and its versions.
4. Delete `/aws/lambda/InputShield311` in CloudWatch Logs.
5. Remove the IAM role if it was created only for this exercise. Keep shared roles and update the guardrail ARN before repeating the lab.

![The final check found none of the four temporary resources. We retained the role for reuse.](images/41.png)

*The final check found none of the four temporary resources. We retained the role for reuse.*

## Exam tips

- For request structure, consider **request validation**. For intent, consider **denied topics**.
- `ApplyGuardrail` evaluates input independently of inference. To assess responses too, add a `source=OUTPUT` step or integrate the guardrail with the model call.

## Summary and conclusion

Revisit cases 3 and 8. Both carried the same email, but only one could proceed after masking. That comparison explains why Lambda inspects the triggered rules instead of treating every intervention alike.

You’re done when you can explain where each request stopped and verify whether inference was attempted. For a real application, repeat the evaluation with examples from your domain, including legitimate questions close to the policy boundary.

[ApplyGuardrail](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_ApplyGuardrail.html) · [API Gateway request validation](https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-method-request-validation.html)
