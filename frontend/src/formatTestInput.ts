// Shows a test's input the way LeetCode writes it: 'name = value' per line, or the two design-problem lists.
export function formatTestInput(input: unknown) {
  const value = input as { arguments?: Record<string, unknown>; operations?: unknown[] }
  if (value.arguments && !Array.isArray(value.arguments)) {
    const parts: string[] = []
    for (const [name, argument] of Object.entries(value.arguments)) {
      parts.push(`${name} = ${JSON.stringify(argument)}`)
    }
    return parts.join('\n')
  }
  return `${JSON.stringify(value.operations)}\n${JSON.stringify(value.arguments)}`
}
