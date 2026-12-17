import { useState, type FormEvent } from 'react';
import { toApiError } from '@/api/client';
import { assistantApi } from '@/api/endpoints';
import type { AssistantResponse } from '@/api/types';
import { PageHeader } from '@/components/ui';

const EXAMPLES = [
  'sell 2 Notebook Pro 14',
  'restock 10 Wireless Mouse',
  'sales this month',
  'sales last month',
  'sales in the last 30 days',
  'sales from 2026-01-01 to 2026-03-31',
];

type Entry =
  | { id: number; role: 'user'; text: string }
  | { id: number; role: 'assistant'; text: string; response: AssistantResponse }
  | { id: number; role: 'error'; text: string };

let nextId = 0;

export default function AssistantPage() {
  const [command, setCommand] = useState('');
  const [history, setHistory] = useState<Entry[]>([]);
  const [running, setRunning] = useState(false);

  const run = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || running) return;
    setHistory((h) => [...h, { id: nextId++, role: 'user', text: trimmed }]);
    setCommand('');
    setRunning(true);
    try {
      const response = await assistantApi.run(trimmed);
      setHistory((h) => [
        ...h,
        { id: nextId++, role: 'assistant', text: response.message, response },
      ]);
    } catch (error) {
      setHistory((h) => [...h, { id: nextId++, role: 'error', text: toApiError(error).message }]);
    } finally {
      setRunning(false);
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void run(command);
  };

  return (
    <>
      <PageHeader
        title="Assistant"
        description="Register movements or ask about sales in plain English. Same rules as the rest of the app."
      />

      <section className="card assistant">
        <div className="chat" aria-live="polite">
          {history.length === 0 && (
            <div className="examples">
              <p className="muted">Try one of these:</p>
              {EXAMPLES.map((example) => (
                <button key={example} type="button" className="chip" onClick={() => run(example)}>
                  {example}
                </button>
              ))}
            </div>
          )}
          {history.map((entry) => (
            <div key={entry.id} className={`bubble bubble-${entry.role}`}>
              {entry.text}
            </div>
          ))}
          {running && <div className="bubble bubble-assistant muted">Thinking…</div>}
        </div>

        <form className="chat-input" onSubmit={submit}>
          <input
            className="input"
            aria-label="Command"
            placeholder="e.g. sell 3 Wireless Mouse"
            maxLength={300}
            value={command}
            onChange={(e) => setCommand(e.target.value)}
          />
          <button type="submit" className="btn btn-primary" disabled={running || !command.trim()}>
            Send
          </button>
        </form>
      </section>
    </>
  );
}
