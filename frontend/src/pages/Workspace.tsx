import Editor from '@monaco-editor/react'

export default function Workspace() {
  return <Editor height="400px" language="python" theme="vs-dark" defaultValue="print('hello')" />
}
