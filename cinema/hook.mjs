// Generate data only. Neither the model nor the story can supply executable code or URLs.
import { getLlama, LlamaChatSession } from "node-llama-cpp";
import fs from "node:fs";
import { fileURLToPath } from "node:url";
const {body: draft, guide} = JSON.parse(fs.readFileSync(0, "utf8"));
const llama = await getLlama({ gpu: false, build: "never" });
const model = await llama.loadModel({
  modelPath: fileURLToPath(
    new URL("../.models/director.gguf", import.meta.url),
  ),
});
const context = await model.createContext({ contextSize: 4096, threads: 3 });
const session = new LlamaChatSession({
  contextSequence: context.getSequence(),
});
const skill = fs.readFileSync(new URL("../vendor/humanizer/SKILL.md", import.meta.url), "utf8");
const rule = "Skip announcements and introductory filler. ";
const grammar = await llama.createGrammarForJsonSchema({
  type: "object", properties: {hook: {type:"string",minLength:1,maxLength:300}}
});
const response = await session.prompt(
  skill.slice(skill.indexOf("# Humanizer"),skill.indexOf("### Voice")) + rule + guide +
  "\nRewrite only this opening in natural spoken English. Keep the same events, tense and point of view. Start directly with a fact from the draft. No commentary. Draft JSON: " + JSON.stringify(draft),
  {grammar, maxTokens:180, temperature:0.25, seed:42}
);
console.log(JSON.stringify(grammar.parse(response)));
await context.dispose();
await model.dispose();
await llama.dispose();
