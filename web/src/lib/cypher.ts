/**
 * "Ask the graph": plain-language questions turned into the restricted, read-only Cypher subset the
 * MCP graph server accepts (one MATCH chain, WHERE on id/name/type with =, CONTAINS, STARTS WITH).
 * The translation is a set of transparent templates, so the generated query is always shown and
 * editable, and nothing is sent to a model.
 */

export interface CypherTemplate {
  id: string;
  /** Natural-language pattern; `{x}` is the slot filled from the question. */
  label: string;
  example: string;
  pattern: RegExp;
  build: (slot: string) => string;
}

function quote(value: string): string {
  return value.replace(/'/g, "").trim().toLowerCase();
}

export const CYPHER_TEMPLATES: CypherTemplate[] = [
  {
    id: "interacts",
    label: "Which drugs interact with {drug}?",
    example: "Which drugs interact with warfarin?",
    pattern: /(?:which|what) drugs? interacts? with (.+?)\??$/i,
    build: (x) => `MATCH (a:Drug)-[r:INTERACTS_WITH]-(b:Drug) WHERE a.name CONTAINS '${quote(x)}' RETURN a, r, b LIMIT 40`,
  },
  {
    id: "enzymes",
    label: "Which enzymes metabolize {drug}?",
    example: "Which enzymes metabolize apixaban?",
    pattern: /(?:which|what) (?:enzymes?|transporters?) (?:metaboli[sz]es?|clears?) (.+?)\??$/i,
    build: (x) => `MATCH (a:Drug)-[r:METABOLIZED_BY]->(e:Enzyme) WHERE a.name CONTAINS '${quote(x)}' RETURN a, r, e LIMIT 25`,
  },
  {
    id: "inhibitors",
    label: "What inhibits {enzyme}?",
    example: "What inhibits CYP3A4?",
    pattern: /(?:what|which drugs?) (?:inhibits?|blocks?) (.+?)\??$/i,
    build: (x) =>
      `MATCH (d:Drug)-[r:INHIBITS]->(e:Enzyme) WHERE e.name CONTAINS '${x.replace(/'/g, "").trim().toUpperCase()}' RETURN d, r, e LIMIT 40`,
  },
  {
    id: "prior-auth",
    label: "Which drugs need prior authorization?",
    example: "Which drugs need prior authorization?",
    pattern: /(?:which|what) drugs? (?:need|require)s? prior auth/i,
    build: () => `MATCH (d:Drug)-[r:REQUIRES_PRIOR_AUTH]->(p:PriorAuthRule) RETURN d, r, p LIMIT 40`,
  },
  {
    id: "dose-rules",
    label: "Which dose rules apply in {condition}?",
    example: "Which dose rules apply in chronic kidney disease stage 4?",
    pattern: /(?:which|what) dose rules? (?:apply|applies) (?:in|to|for) (.+?)\??$/i,
    build: (x) => `MATCH (r:DoseRule)-[a:APPLIES_TO]->(c:Condition) WHERE c.name CONTAINS '${quote(x)}' RETURN r, a, c LIMIT 40`,
  },
  {
    id: "contraindicated",
    label: "What is contraindicated in {condition}?",
    example: "What is contraindicated in pregnancy?",
    pattern: /(?:what|which drugs?) (?:is|are) contraindicated in (.+?)\??$/i,
    build: (x) => `MATCH (d)-[r:CONTRAINDICATED_IN]->(c:Condition) WHERE c.name CONTAINS '${quote(x)}' RETURN d, r, c LIMIT 40`,
  },
  {
    id: "treats",
    label: "What treats {condition}?",
    example: "What treats atrial fibrillation?",
    pattern: /(?:what|which drugs?) treats? (.+?)\??$/i,
    build: (x) => `MATCH (d:Drug)-[r:TREATS]->(c:Condition) WHERE c.name CONTAINS '${quote(x)}' RETURN d, r, c LIMIT 40`,
  },
  {
    id: "drug-enzyme-drug",
    label: "Interaction chains through {enzyme}",
    example: "Interaction chains through CYP2C19",
    pattern: /(?:interaction )?chains? (?:through|via) (.+?)\??$/i,
    build: (x) =>
      `MATCH (a:Drug)-[r1:INHIBITS|INDUCES]->(e:Enzyme)<-[r2:METABOLIZED_BY]-(b:Drug) WHERE e.name CONTAINS '${x.replace(/'/g, "").trim().toUpperCase()}' RETURN a, r1, e, r2, b LIMIT 30`,
  },
];

/** Translate a question with the first matching template, or null when none applies. */
export function toCypher(question: string): { template: CypherTemplate; cypher: string } | null {
  const text = question.trim();
  for (const template of CYPHER_TEMPLATES) {
    const match = template.pattern.exec(text);
    if (match) return { template, cypher: template.build(match[1] ?? "") };
  }
  return null;
}

/** Already Cypher? (MATCH ... RETURN ...) */
export function looksLikeCypher(text: string): boolean {
  return /^\s*MATCH\s*\(/i.test(text) && /\bRETURN\b/i.test(text);
}
