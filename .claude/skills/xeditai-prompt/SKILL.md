---
name: xeditai-prompt
description: Enhance a draft prompt with the xeditai-prompt MCP service for user review.
disable-model-invocation: true
---

Use this skill when the user explicitly asks to enhance a draft prompt. Call the xeditai-prompt MCP server's enhance_prompt tool once. Pass the draft in $ARGUMENTS verbatim without the invocation marker. Pass a named profile only when the user specifies one, and supply public_topic only when the user explicitly provides the public search text. Pass selected prior user turns only when the user asks to use that context. Supply them in chronological order in prior_turns. Keep assistant turns and tool output out of prior_turns. Do not include inferred search topics. If there is no draft, ask for one.

Show enhanced_prompt verbatim in a copyable block. Put source IDs, any review_note, and any unavailable lookups outside the block. End with “Reply `edit <changes>` to revise this draft, `submit` to run it, or `cancel` to discard it.”

For the next reply in the same conversation, use the most recently displayed draft. On `edit <changes>`, call enhance_prompt with the current draft and the user's requested revisions. Keep the same profile unless the user changes it. Show the revised draft and the same choices. On `edit` alone, ask what to change. On an explicit `submit`, proceed with the displayed draft as the user's task under the normal permissions. On `cancel`, close the review. If no draft is available or the reply is ambiguous, ask for clarification before running anything. Do not substitute another model if the MCP service is unavailable.

