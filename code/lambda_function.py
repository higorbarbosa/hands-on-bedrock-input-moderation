"""InputShield: one JSON field, one input guardrail, no raw message logs."""
import json
import os

import boto3

runtime = boto3.client("bedrock-runtime")
MODEL = "amazon.nova-lite-v1:0"


def inspect_input(text):
    result = runtime.apply_guardrail(
        guardrailIdentifier=os.environ["GUARDRAIL_ID"],
        guardrailVersion=os.environ["GUARDRAIL_VERSION"],
        source="INPUT",
        content=[{"text": {"text": text}}],
    )
    if result["action"] == "NONE":
        return "ALLOWED", "NONE", text

    # Forward only an explicit email-only anonymization. Any block wins.
    findings = []
    for assessment in result.get("assessments", []):
        for policy, data in assessment.items():
            if policy in ("invocationMetrics", "appliedGuardrailDetails"):
                continue
            if policy not in ("contentPolicy", "topicPolicy", "wordPolicy",
                              "sensitiveInformationPolicy"):
                return "BLOCKED", "UNKNOWN", None
            for entries in data.values():
                for item in entries:
                    if item.get("action") == "BLOCKED":
                        return "BLOCKED", item.get("type", policy), None
                    if item.get("action") != "NONE":
                        findings.append((item.get("action"), item.get("type")))
    outputs = result.get("outputs", [])
    if (result["action"] == "GUARDRAIL_INTERVENED" and findings
            and set(findings) == {("ANONYMIZED", "EMAIL")} and len(outputs) == 1):
        safe = outputs[0].get("text", "")
        if safe and safe != text and "@" not in safe:
            return "ANONYMIZED", "EMAIL", safe
    return "BLOCKED", "OTHER", None


def lambda_handler(event, context):
    audit = {"requestId": context.aws_request_id, "modelAttempted": False,
             "modelInvoked": False}

    def respond(status, decision, policy, answer=None):
        audit.update(decision=decision, policy=policy, status=status)
        print(json.dumps(audit))
        return {"statusCode": status, "headers": {"Content-Type": "application/json"},
                "body": json.dumps(dict(audit, answer=answer))}

    try:
        data = json.loads(event["body"])
        assert_valid = (isinstance(data, dict) and set(data) == {"message"}
                        and isinstance(data["message"], str)
                        and 0 < len(data["message"].strip()) and len(data["message"]) <= 500)
        if not assert_valid or event.get("isBase64Encoded"):
            raise ValueError()
    except (KeyError, TypeError, ValueError):
        return respond(400, "INVALID", "SCHEMA")

    try:
        decision, policy, safe = inspect_input(data["message"])
    except Exception:
        return respond(503, "UNAVAILABLE", "GUARDRAIL")
    if safe is None:
        return respond(403, decision, policy)
    try:
        audit["modelAttempted"] = True
        response = runtime.converse(
            modelId=MODEL,
            system=[{"text": "Provide concise IT support only. Never ask for credentials."}],
            messages=[{"role": "user", "content": [{"text": safe}]}],
            inferenceConfig={"maxTokens": 120, "temperature": 0},
        )
        audit["modelInvoked"] = True
        answer = response["output"]["message"]["content"][0]["text"]
    except Exception:
        return respond(502, "UNAVAILABLE", "MODEL")
    return respond(200, decision, policy, answer)
