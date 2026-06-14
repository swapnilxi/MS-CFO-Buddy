from __future__ import annotations

import os
import json
import re
import logging
from dataclasses import dataclass
from typing import Dict, List, Any

from app.databases.db_postgres import similarity_search
from app.voice_engine.document_processor import EmbeddingService

from ...core.schemas import RagQueryResponse
from .financial_math_service import FinancialMathService


@dataclass
class KnowledgeChunk:
    source: str
    text: str
    keywords: List[str]


class LLMRagService(FinancialMathService):
    """LLM interaction and RAG retrieval service with Neon DB."""

    def __init__(self) -> None:
        self._chunks: List[KnowledgeChunk] = []
        # We no longer load from files. We use Neon DB directly.
        self._embedding_service = EmbeddingService()
        # Conversational state store
        self.session_state = {
            "intent": None,  # 'runway' or 'ltv'
            "params": {},
            "currency": None,
            "mode": None
        }

    def _call_llm(self, prompt: str) -> str:
        """Call LLM (DeepSeek or Bedrock) to generate grounded RAG response based on LLM_PROVIDER."""
        import os
        import json
        
        provider = os.getenv("LLM_PROVIDER", "bedrock").lower()
        
        if provider == "deepseek":
            try:
                import openai
                client = openai.OpenAI(
                    api_key=os.getenv("DEEPSEEK_API_KEY"),
                    base_url="https://api.deepseek.com"
                )
                model_id = os.getenv("DEEPSEEK_MODEL_ID", "deepseek-chat")
                response = client.chat.completions.create(
                    model=model_id,
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=1024,
                    temperature=0.2
                )
                return response.choices[0].message.content
            except Exception as e:
                import logging
                logging.getLogger("voice-engine").error(f"[LLM] DeepSeek failed: {e}")
                return f"Error invoking DeepSeek LLM to generate answer. Details: {e}"
        
        # Bedrock fallback
        import boto3
        region = os.getenv("AWS_REGION", "us-east-1")
        client = boto3.client("bedrock-runtime", region_name=region)
        model_id = "amazon.nova-pro-v1:0"

        body = json.dumps({
            "messages": [
                {"role": "user", "content": [{"text": prompt}]}
            ],
            "inferenceConfig": {
                "maxTokens": 1024,
                "temperature": 0.2
            }
        })

        try:
            response = client.invoke_model(
                modelId=model_id,
                contentType="application/json",
                accept="application/json",
                body=body
            )
            response_body = json.loads(response["body"].read())
            return response_body["output"]["message"]["content"][0]["text"]
        except Exception as e:
            try:
                # Fallback to Claude
                claude_model_id = "anthropic.claude-3-5-sonnet-20240620-v1:0"
                claude_body = json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 1024,
                    "temperature": 0.2,
                    "messages": [
                        {"role": "user", "content": prompt}
                    ]
                })
                response = client.invoke_model(
                    modelId=claude_model_id,
                    contentType="application/json",
                    accept="application/json",
                    body=claude_body
                )
                response_body = json.loads(response["body"].read())
                return response_body["content"][0]["text"]
            except Exception as ex:
                import logging
                logging.getLogger("voice-engine").error(f"[LLM] Both Nova Pro and Claude failed: {ex}")
                return f"Error invoking LLM to generate answer. Details: {e}"

    def _load_knowledge_files(self) -> None:
        """DEPRECATED: Now using Neon DB for RAG."""
        pass

    def _split_by_headers(self, text: str) -> List[str]:
        """Split markdown text into sections by ## headers."""
        import re
        parts = re.split(r'\n(?=##\s)', text)
        return [p.strip() for p in parts if p.strip()]

    def _extract_keywords(self, text: str) -> List[str]:
        """Extract meaningful keywords from a text chunk."""
        text_lower = text.lower()
        financial = [
            "revenue", "cost", "margin", "burn", "runway", "cash", "balance",
            "funding", "profit", "loss", "expense", "fixed", "variable",
            "contribution", "gross", "net", "aov", "mrr", "arpu",
            "unit economics", "break-even", "breakeven",
        ]
        operational = [
            "delivery", "rider", "congestion", "sla", "on-time", "late",
            "store", "fleet", "utilization", "idle", "queue", "fulfillment",
            "zone", "packing", "dispatch",
        ]
        strategic = [
            "growth", "churn", "retention", "cac", "ltv", "lifetime",
            "acquisition", "discount", "cohort", "segment", "subscriber",
            "repeat", "payback", "scenario", "expansion", "series",
            "investor", "kpi", "metric", "performance", "target",
        ]
        product = [
            "feature", "tech", "stack", "milestone", "phase", "prd",
            "cv engine", "computer vision", "dashboard", "api",
        ]

        all_terms = financial + operational + strategic + product
        found = [term for term in all_terms if term in text_lower]
        return found

    async def retrieve_context(self, query: str, top_k: int = 15) -> tuple[List[str], List[str]]:
        """Retrieve the most relevant knowledge chunks from Neon DB for a query."""
        try:
            query_embedding = self._embedding_service.generate_embedding(query)
            hits = await similarity_search(query_embedding, limit=10)
            
            context = []
            sources = []
            
            if hits:
                context = [h["content"] for h in hits]
                sources = [h["source"] or "unknown" for h in hits]

            priority_terms = ["EBITDA", "LTV", "CAC", "MTU", "2023", "2022", "Annual Report"]
            matched_terms = [t for t in priority_terms if t.lower() in query.lower()]
            
            if matched_terms or not hits or len(hits) < 3:
                import logging
                logging.getLogger("voice-engine").info(f"[RAG] Keyword search triggered for: {matched_terms}")
                from app.databases.db_postgres import get_pool, TABLE_NAME
                pool = await get_pool()
                async with pool.acquire() as conn:
                    search_term = matched_terms[0] if matched_terms else max(query.split(), key=len)
                    rows = await conn.fetch(
                        f'SELECT content, source FROM "{TABLE_NAME}" WHERE content ILIKE $1 ORDER BY id DESC LIMIT 10',
                        f'%{search_term}%'
                    )
                    for r in rows:
                        if r["content"] not in context:
                            context.append(r["content"])
                            sources.append(r["source"] or "unknown")

            if not context:
                return ["No specific knowledge found in the database for this query."], ["system"]
            
            return context, sources
        except Exception as e:
            import logging
            logging.getLogger("voice-engine").error(f"[RAG] DB search error: {e}")
            return ["Error retrieving knowledge from the database."], ["error"]

    async def rag_answer(self, query: str) -> RagQueryResponse:
        """RAG-powered answer using Neon DB knowledge retrieval with dynamic simulations."""
        import re
        import logging
        logger = logging.getLogger("voice-engine")

        # --- Step 1: Continuous Conversational Logic (Simulation) ---
        query_l = query.lower()
        
        simple_indicators = ["what is", "what are", "formula", "define", "explain", "how do you calculate", "how to calculate", "what does"]
        is_simple = any(phrase in query_l for phrase in simple_indicators)
        
        is_runway = not is_simple and any(kw in query_l for kw in ["runway", "burn", "months left"])
        is_ltv = not is_simple and any(kw in query_l for kw in ["ltv", "cac", "ratio", "unit economics"])
        
        new_intent = "runway" if is_runway else "ltv" if is_ltv else None

        if new_intent and new_intent != self.session_state["intent"]:
            self.session_state["intent"] = new_intent
            self.session_state["params"] = {}
            self.session_state["currency"] = None
            self.session_state["mode"] = None

        is_mode_answer = False
        if self.session_state["intent"] and self.session_state.get("mode") is None:
            if query_l.strip() in ["yes", "y", "sure", "ok", "okay"] or "document" in query_l:
                self.session_state["mode"] = "rag"
                is_mode_answer = True
            elif "proceed" in query_l or "value" in query_l or query_l.strip() in ["no", "n"]:
                self.session_state["mode"] = "manual"
                is_mode_answer = True

        extracted = {}
        if not is_mode_answer:
            extracted = self.extract_growth_parameters(query)
        
        any_labeled = False
        for k, v in extracted.items():
            if v is not None and k not in ["currency_symbol", "raw_numbers", "marketing_multiplier", "marketing_increase_pct"]:
                self.session_state["params"][k] = v
                any_labeled = True

        if not any_labeled and extracted.get("raw_numbers") and self.session_state["intent"]:
            intent = self.session_state["intent"]
            if intent == "runway":
                req = ["cash_balance", "fixed_cost", "variable_cost", "revenue"]
            else:
                req = ["aov", "cogs", "churn_rate", "frequency", "cac"]
            
            missing_for_mapping = [p for p in req if self.session_state["params"].get(p) is None]
            
            numbers = extracted["raw_numbers"]
            for i in range(min(len(numbers), len(missing_for_mapping))):
                self.session_state["params"][missing_for_mapping[i]] = numbers[i]
                any_labeled = True

        if extracted.get("currency_symbol"):
            self.session_state["currency"] = extracted["currency_symbol"]

        if self.session_state["intent"]:
            if self.session_state["intent"] == "runway":
                req = ["cash_balance", "fixed_cost", "variable_cost", "revenue"]
                if self.session_state["params"].get("burn_rate"):
                    missing = [p for p in ["cash_balance"] if self.session_state["params"].get(p) is None]
                else:
                    missing = [p for p in req if self.session_state["params"].get(p) is None]

                if missing:
                    if self.session_state.get("mode") is None:
                        import json
                        yield json.dumps({"type": "result", "data": RagQueryResponse(
                            query=query,
                            context_snippets=[],
                            metrics={"status": "waiting_for_mode"},
                            insight="Determining data extraction preference.",
                            recommendation="Choose data source.",
                            answer="Before we proceed, I need a few more details. Would you like me to fetch the missing information directly from your official documents? (Reply **'yes'** to use documents, or **'proceed with my value'** to enter them manually)."
                        ).model_dump()}) + "\n"
                        return
                    elif self.session_state["mode"] == "rag":
                        import json
                        yield json.dumps({"type": "tool", "name": "RAG Document Retrieval..."}) + "\n"
                        search_q = f"runway {' '.join(missing)}"
                        context_tmp, _ = await self.retrieve_context(search_q, top_k=5)
                        yield json.dumps({"type": "tool", "name": "LLM Parameter Extraction..."}) + "\n"
                        prompt = ("Extract the following missing financial values from the context:\n"
                                  f"Missing: {', '.join(missing)}\n\nContext:\n" + "\n".join(context_tmp) + "\n\n"
                                  "Output ONLY a valid JSON object mapping the missing keys to numerical float values. If a value is missing, do not include the key.")
                        llm_out = self._call_llm(prompt)
                        try:
                            import re, json
                            clean = re.sub(r'```json|```', '', llm_out).strip()
                            extracted_vals = json.loads(clean)
                            for k, v in extracted_vals.items():
                                if k in missing:
                                    self.session_state["params"][k] = float(v)
                        except Exception:
                            pass
                        missing = [p for p in req if self.session_state["params"].get(p) is None]
                        
                        if self.session_state["params"].get("cac") is None:
                            if self.session_state["params"].get("marketing_spend") is None or self.session_state["params"].get("new_customers") is None:
                                missing.append("CAC (or Marketing Spend & New Customers)")

                        if missing:
                            self.session_state["mode"] = "manual"
                            
                    if missing and self.session_state.get("mode") == "manual":
                        import json
                        missing_labels = [p.replace("_", " ").title() for p in missing]
                        yield json.dumps({"type": "result", "data": RagQueryResponse(
                            query=query,
                            context_snippets=[],
                            metrics={"status": "waiting_for_info", "missing": ", ".join(missing)},
                            insight=f"Building runway model. Progress: {len(req)-len(missing)}/{len(req)} params.",
                            recommendation="Please provide the missing financial variables.",
                            answer=f"I couldn't find all the details. To calculate the **Runway**, I still need: **{', '.join(missing_labels)}**. Please provide them."
                        ).model_dump()}) + "\n"
                        return
                
                cash = self.session_state["params"].get("cash_balance") or 0
                burn = self.session_state["params"].get("burn_rate")
                mkt = self.session_state["params"].get("marketing_spend") or 0
                if burn is None:
                    burn = (self.session_state["params"].get("fixed_cost", 0) + 
                            self.session_state["params"].get("variable_cost", 0) + mkt) - \
                           self.session_state["params"].get("revenue", 0)
                
                import json
                yield json.dumps({"type": "tool", "name": "Executing Runway Formula..."}) + "\n"
                import json
                yield json.dumps({"type": "tool", "name": "runway tool calling..."}) + "\n"
                runway = cash / burn if burn > 0 else float('inf')
                final_metrics = {"burn": burn, "runway": "Infinite" if runway == float('inf') else round(runway, 1)}
                currency = self.session_state["currency"] or "INR "
                simulation_ui = (
                    f"\n\n📊 **Final Runway Analysis**\n"
                    f"- Cash Balance: {currency}{cash:,.0f}\n"
                    f"- Monthly Burn: {currency}{abs(burn):,.0f}\n"
                    f"- **Projected Runway**: {final_metrics['runway']} months"
                )
                sim_data_str = f"CALCULATED RUNWAY METRICS: {final_metrics} (Currency: {currency})"

            elif self.session_state["intent"] == "ltv":
                req = ["aov", "cogs", "churn_rate", "frequency"]
                missing = [p for p in req if self.session_state["params"].get(p) is None]
                
                if self.session_state["params"].get("cac") is None:
                    if self.session_state["params"].get("marketing_spend") is None or self.session_state["params"].get("new_customers") is None:
                        missing.append("cac")
                        missing.append("marketing_spend")
                        missing.append("new_customers")

                if missing:
                    if self.session_state.get("mode") is None:
                        import json
                        yield json.dumps({"type": "result", "data": RagQueryResponse(
                            query=query,
                            context_snippets=[],
                            metrics={"status": "waiting_for_mode"},
                            insight="Determining data extraction preference.",
                            recommendation="Choose data source.",
                            answer="Before we proceed, I need a few more details. Would you like me to fetch the missing information directly from your official documents? (Reply **'yes'** to use documents, or **'proceed with my value'** to enter them manually)."
                        ).model_dump()}) + "\n"
                        return
                    elif self.session_state["mode"] == "rag":
                        import json
                        yield json.dumps({"type": "tool", "name": "RAG Document Retrieval..."}) + "\n"
                        search_q = f"ltv unit economics {' '.join(missing)}"
                        context_tmp, _ = await self.retrieve_context(search_q, top_k=5)
                        yield json.dumps({"type": "tool", "name": "LLM Parameter Extraction..."}) + "\n"
                        prompt = ("Extract the following missing financial values from the context:\n"
                                  f"Missing keys to find: {', '.join(missing)}\n\nContext:\n" + "\n".join(context_tmp) + "\n\n"
                                  "Output ONLY a valid JSON object mapping the missing keys to numerical float values. Example keys: aov, cogs, churn_rate, frequency, cac, marketing_spend, new_customers. If a value is missing, do not include the key. NO MARKDOWN.")
                        llm_out = self._call_llm(prompt)
                        try:
                            import re, json
                            clean = re.sub(r'```json|```', '', llm_out).strip()
                            json_match = re.search(r'\{.*\}', clean, re.DOTALL)
                            if json_match:
                                clean = json_match.group(0)
                            extracted_vals = json.loads(clean)
                            for k, v in extracted_vals.items():
                                k_lower = k.lower()
                                if k_lower in ["aov", "cogs", "churn_rate", "frequency", "cac", "marketing_spend", "new_customers", "cash_balance", "fixed_cost", "variable_cost", "revenue"]:
                                    val_str = str(v).replace(',', '').replace('%', '').replace('$', '').replace('INR', '').replace(' ', '')
                                    self.session_state["params"][k_lower] = float(val_str)
                        except Exception:
                            pass
                        
                        missing = [p for p in req if self.session_state["params"].get(p) is None]
                        
                        if self.session_state["params"].get("cac") is None:
                            if self.session_state["params"].get("marketing_spend") is None or self.session_state["params"].get("new_customers") is None:
                                missing.append("cac")
                                missing.append("marketing_spend")
                                missing.append("new_customers")

                        if missing:
                            self.session_state["mode"] = "manual"
                            
                    if missing and self.session_state.get("mode") == "manual":
                        import json
                        missing_labels = [p.replace("_", " ").title() for p in missing]
                        yield json.dumps({"type": "result", "data": RagQueryResponse(
                            query=query,
                            context_snippets=[],
                            metrics={"status": "waiting_for_info", "missing": ", ".join(missing)},
                            insight="Gathering LTV parameters...",
                            recommendation="Provide the missing values to evaluate your unit economics.",
                            answer=f"I couldn't find all the details. I still need: **{', '.join(missing_labels)}**. What are those values?"
                        ).model_dump()}) + "\n"
                        return

                import json
                yield json.dumps({"type": "tool", "name": "ltv to cac ratio tool calling..."}) + "\n"
                calc = self.calculate_growth_metrics(
                    aov=self.session_state["params"]["aov"],
                    cogs=self.session_state["params"]["cogs"],
                    churn_rate=self.session_state["params"]["churn_rate"],
                    marketing_spend=self.session_state["params"].get("marketing_spend", 0),
                    new_customers=self.session_state["params"].get("new_customers", 1),
                    frequency=self.session_state["params"].get("frequency", 1.0),
                    cac=self.session_state["params"].get("cac")
                )
                final_metrics = calc
                currency = self.session_state["currency"] or "INR "
                simulation_ui = (
                    f"\n\n📊 **Final Unit Economics Simulation**\n"
                    f"- LTV: {currency}{calc['ltv']:,.0f} | CAC: {currency}{calc['cac']:,.0f}\n"
                    f"- **LTV:CAC Ratio**: {calc['ltv_cac_ratio']}x ({calc['status']})"
                )
                sim_data_str = f"CALCULATED UNIT ECONOMICS: {calc} (Currency: {currency})"
        else:
            simulation_ui = ""
            sim_data_str = ""
            final_metrics = {}

        # --- Step 2: Core Research (RAG) ---
        context = []
        sources = []
        try:
            context, sources = await self.retrieve_context(query, top_k=5)
        except Exception as e:
            logger.warning(f"[RAG] Search error: {e}")

        # --- Step 3: Build LLM Prompt & Invoke Bedrock ---
        combined_context = "\n\n---\n\n".join(context)
        
        if is_simple or not sim_data_str:
            prompt = (
                "You are CFO Buddy, a verified financial analyst agent.\n"
                "Your task is to answer the user's question using the provided context.\n\n"
                f"Context from Knowledge Base:\n{combined_context}\n\n"
                "CRITICAL RULES:\n"
                "1. Base your answer ONLY on the context provided.\n"
                "2. Keep it professional and concise.\n\n"
                f"User Question: {query}\n\n"
                "Formatting Rules:\n"
                "1. 'answer': Explain the concept or formula using the context. Keep it to 2-3 concise sentences.\n"
                "2. 'insight': Strategic takeaway related to the concept.\n"
                "3. 'recommendation': General professional action or advice.\n\n"
                "JSON Response (Valid JSON ONLY without markdown):"
            )
        else:
            used_values = [f"{k}: {v}" for k, v in self.session_state["params"].items()]
            ground_truth_str = f"INPUTS USED FOR SESSION: {', '.join(used_values)}"
            
            prompt = (
                "You are CFO Buddy, a verified financial analyst agent.\n"
                "Your task is to explain the financial results to the user.\n\n"
                f"=== {ground_truth_str} ===\n"
                f"=== {sim_data_str} ===\n\n"
                f"Context from Knowledge Base:\n{combined_context}\n\n"
                "CRITICAL RULES:\n"
                "1. These calculations ARE BASED on the user's inputs. Never say they were not used.\n"
                "2. You must use the EXACT numbers from the 'CALCULATED' block above in your explanation.\n"
                "3. Keep it professional and concise.\n\n"
                f"User Question: {query}\n\n"
                "Formatting Rules:\n"
                "1. 'answer': Explain the result using the provided numbers. Mention that it was calculated using their input. Keep it to 2 concise sentences.\n"
                "2. 'insight': Strategic takeaway.\n"
                "3. 'recommendation': Professional action.\n\n"
                "JSON Response (Valid JSON ONLY without markdown):"
            )

        import json
        yield json.dumps({"type": "tool", "name": "Financial Strategist Analysis..."}) + "\n"
        llm_response = self._call_llm(prompt)
        
        answer, insight, recommendation = "", "", ""
        try:
            import re, json
            clean_response = llm_response
            json_match = re.search(r'\{.*\}', clean_response, re.DOTALL)
            if json_match:
                clean_response = json_match.group(0)
            clean_response = re.sub(r'```json|```', '', clean_response).strip()
            parsed = json.loads(clean_response)
            answer = parsed.get("answer", "")
            insight = parsed.get("insight", "")
            recommendation = parsed.get("recommendation", "")
        except Exception as e:
            import re
            answer_match = re.search(r'"answer"\s*:\s*"([^"]+)"', llm_response)
            if answer_match:
                answer = answer_match.group(1)
            else:
                answer = llm_response.replace('{', '').replace('}', '').replace('"', '')
            insight, recommendation = "Synthesis complete.", "Review reports."

        if sim_data_str:
            self.session_state["intent"] = None
            self.session_state["params"] = {}

        tool_msg = None
        if sim_data_str:
            tool_msg = "runway tool calling..." if "RUNWAY" in sim_data_str else "ltv to cac ratio tool calling..."

        import json
        yield json.dumps({"type": "result", "data": RagQueryResponse(
            query=query,
            context_snippets=[f"[{src}] {txt[:300]}..." for src, txt in zip(sources, context)],
            metrics=final_metrics or {"info": "Metrics in text"},
            insight=insight,
            recommendation=recommendation,
            answer=answer + simulation_ui,
            tool_called=tool_msg
        ).model_dump()}) + "\n"
        return
