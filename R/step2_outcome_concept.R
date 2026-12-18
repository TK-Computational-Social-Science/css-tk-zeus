# step2_outcome_concept.R -- STEP 2 OUTCOME CONCEPT: the concept at the level of the individual person.
#
# Sourced by step1_outcome_topic.R (uses its variables: concept, definition, survey_item, names_all, topic, OUT).
# Step 1 read the field broadly, with its theoretical and qualitative work and every level it is studied at.
# The survey item, and the studies step 3 codes, are about individual persons. So here the language model states
# the concept as a property of individuals: what counts, what does not (the same word for groups, institutions or
# societies), and which neighbouring forms are variants. Your definition stays in charge: the scope is added to
# step 3's coding instructions, and the report says where it departs from your wording.
# The check that the survey item and the concept run the same way (direction_check.json) belongs to this step too;
# it is made before the searches, in step1_outcome_topic.R.
# Output (in output/outcome/): concept_focus.json (editable; reused until the inputs change).

message("\n[C/6] Step 2: the concept at the level of the individual person")
focus <- narrow_subject(list(name = concept, definition = definition, kind = "concept",
                             extra = c(paste0("Also called: ", paste(setdiff(names_all, concept), collapse = ", ")),
                                       paste0("Survey item that measures it: ", survey_item))),
                        topic$map, OUT)
