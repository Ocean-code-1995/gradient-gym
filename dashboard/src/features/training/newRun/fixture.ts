import { recipe } from "../../../api/client";
import YAML from "yaml";
import local from "../../../../../configs/experiments/mbpp-sft.yaml?raw";
function normalized(text: string) {
  const raw = YAML.parse(text);
  return recipe.parse({
    ...raw,
    experiment: { tags: [], run_name: null, ...raw.experiment },
    execution: {
      budget: null,
      training: null,
      evaluation: null,
      ...raw.execution,
    },
    evaluation: raw.evaluation ?? null,
    artifacts: {
      output_dir: null,
      model: raw.artifacts?.model ?? null,
      save: {
        checkpoints: true,
        prepared_dataset: true,
        ...raw.artifacts?.save,
      },
    },
  });
}
export const config = normalized(local);
