# step5_predictor_concept.R -- STEP 5 PREDICTOR CONCEPT: the predictor at the level of the individual person.
#
# Sourced by step4_predictor_topic.R (uses its variables: predictor, predictor_definition, mechanism, outcome, gen, topic, OUT).
# Step 4 read the field broadly. The mechanism is about what happens to or in a person, and the studies step 6
# codes test effects on individuals. So here the language model states the predictor as something an individual
# does, experiences or is exposed to: what counts, what does not, and which neighbouring forms are variants
# (2026-12-18: the predictor was named "intergroup perspective taking", the search phrases were general, and 288 of
# 339 findings turned out to be on variants). It also says which search phrases name exactly this predictor.
# The predictor's definition (generated.json) stays in charge: the scope is added to step 6's coding instructions.
# Output (in output/predictor/): concept_focus.json (editable; reused until the inputs change).

message("\n[C/5] Step 5: the predictor at the level of the individual person")
focus <- narrow_subject(list(name = predictor, definition = predictor_definition, kind = "predictor",
                             extra = c(paste0("The researcher's mechanism: ", mechanism),
                                       paste0("The outcome it should change, reviewed separately: ", outcome)),
                             terms = gen$predictor_terms),
                        topic$map, OUT)
