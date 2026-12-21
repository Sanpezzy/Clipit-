// Generate data only. Neither the model nor the story can supply executable code or URLs.
import { getLlama, LlamaChatSession } from "node-llama-cpp";
import fs from "node:fs";
import { fileURLToPath } from "node:url";
const lines = JSON.parse(fs.readFileSync(0, "utf8"));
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
const word = { type: "string", minLength: 1, maxLength: 32 };
const object = (properties) => ({ type: "object", properties });
const many = (items, n) => ({ type: "array", items, minItems: n, maxItems: n });
const color = {
  enum: [
    "brass",
    "ivory",
    "red",
    "amber",
    "teal",
    "indigo",
    "rose",
    "blue",
    "green",
    "silver",
    "purple",
    "black",
  ],
};
const part = object({
  detail: word,
  form: { enum: ["sphere", "box", "cone", "ring", "cylinder"] },
  color,
  attach: {
    enum: [
      "crown",
      "ear",
      "back",
      "cheek",
      "chest",
      "shoulder",
      "foot",
      "antenna",
    ],
  },
  size: { enum: ["tiny", "medium", "large"] },
});
const character = object({
  name: word,
  kind: word,
  feature: word,
  material: word,
  body: color,
});
const place = object({ place: word, landmark: word, sky: color });
const grammar = await llama.createGrammarForJsonSchema(
  object({ lead: character, second: character, locations: many(place, 3) }),
);
const response = await session.prompt(
  "Read this short film.\n" +
    lines.join(" ") +
    "\nExtract the narrator and one OTHER character. Give each a different name, species or kind, one wearable object as a feature, material and costume color. List three different physical locations mentioned with one visible object at each. Use short concrete nouns.",
  {
    grammar,
    maxTokens: 475,
    temperature: 0.78,
    seed: 391,
    repeatPenalty: { penalty: 1.14, lastTokens: 128 },
  },
);
console.log(JSON.stringify(grammar.parse(response)));
await context.dispose();
await model.dispose();
await llama.dispose();
