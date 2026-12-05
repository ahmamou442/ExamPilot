import { useEffect, useRef, useState, type DragEvent, type FormEvent } from 'react';
import { ArrowLeft, Check, FileText, UploadCloud, X } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { coursesApi, errorMessage } from '../api';
import { Banner } from '../components/Feedback';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { useCourses } from '../lib/courses';
import { formatBytes } from '../lib/format';

const MAX_MB = 30;
const MAX_FILES = 10;

// Shown one after another while the server works (it does not report real progress).
const STEPS = [
  { label: 'Uploading your files', after: 0 },
  { label: 'Reading the text of every page', after: 2 },
  { label: 'Finding chapters and key concepts', after: 7 },
  { label: 'Building your knowledge map', after: 18 },
];

function isPdf(file: File) {
  return file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf');
}

export function NewCoursePage() {
  useDocumentTitle('New course');
  const navigate = useNavigate();
  const { refresh } = useCourses();
  const inputRef = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [title, setTitle] = useState('');
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    if (!busy) return;
    setSeconds(0);
    const timer = window.setInterval(() => setSeconds((value) => value + 1), 1000);
    return () => window.clearInterval(timer);
  }, [busy]);

  function addFiles(list: FileList | null) {
    if (!list) return;
    const incoming = Array.from(list);
    const problems: string[] = [];
    const accepted: File[] = [];

    for (const file of incoming) {
      if (!isPdf(file)) problems.push(`${file.name} is not a PDF.`);
      else if (file.size > MAX_MB * 1024 * 1024) problems.push(`${file.name} is larger than ${MAX_MB} MB.`);
      else if (file.size === 0) problems.push(`${file.name} is empty.`);
      else accepted.push(file);
    }

    const merged = [...files];
    for (const file of accepted) {
      if (!merged.some((item) => item.name === file.name && item.size === file.size)) merged.push(file);
    }
    if (merged.length > MAX_FILES) problems.push(`You can upload up to ${MAX_FILES} PDFs at a time.`);
    setFiles(merged.slice(0, MAX_FILES));
    setError(problems.join(' '));
  }

  function onDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    addFiles(event.dataTransfer.files);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!files.length) {
      setError('Choose at least one PDF.');
      return;
    }
    const form = new FormData();
    files.forEach((file) => form.append('files', file));
    if (title.trim()) form.append('title', title.trim());

    setBusy(true);
    setError('');
    try {
      const course = await coursesApi.upload(form);
      await refresh();
      navigate(`/courses/${course.id}`, { replace: true });
    } catch (cause) {
      setError(errorMessage(cause, 'Upload failed. Try again.'));
      setBusy(false);
      void refresh();
    }
  }

  if (busy) {
    const current = STEPS.filter((step) => seconds >= step.after).length - 1;
    return (
      <div className="processing" role="status" aria-live="polite">
        <div className="processing-card">
          <h1>Preparing “{title.trim() || files[0]?.name.replace(/\.pdf$/i, '')}”</h1>
          <p className="muted">This usually takes under a minute. Keep this tab open.</p>
          <ol className="processing-steps">
            {STEPS.map((step, index) => (
              <li key={step.label} className={index < current ? 'done' : index === current ? 'active' : ''}>
                <span className="processing-dot">{index < current ? <Check size={14} /> : index === current ? <i className="pulse-dot" /> : null}</span>
                {step.label}
              </li>
            ))}
          </ol>
          <p className="processing-time">{seconds}s</p>
        </div>
      </div>
    );
  }

  const totalSize = files.reduce((sum, file) => sum + file.size, 0);

  return (
    <>
      <Link to="/" className="back-link">
        <ArrowLeft size={16} /> Home
      </Link>
      <header className="page-header">
        <div>
          <h1>Add a course</h1>
          <p className="lead">Upload the PDFs for one class. ExamPilot reads them and builds a map of the concepts to learn.</p>
        </div>
      </header>

      <form className="upload-form" onSubmit={(event) => void submit(event)} noValidate>
        <div
          className={`dropzone${dragging ? ' dragging' : ''}${files.length ? ' has-files' : ''}`}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
        >
          <UploadCloud size={32} aria-hidden="true" />
          <p>
            <strong>Drop PDFs here</strong> or{' '}
            <button type="button" className="link-button" onClick={() => inputRef.current?.click()}>
              browse your files
            </button>
          </p>
          <span className="muted">Up to {MAX_FILES} files, {MAX_MB} MB each. Text PDFs work best.</span>
          <input
            ref={inputRef}
            id="course-files"
            type="file"
            accept="application/pdf,.pdf"
            multiple
            className="visually-hidden"
            tabIndex={-1}
            onChange={(event) => {
              addFiles(event.target.files);
              event.target.value = '';
            }}
          />
        </div>

        {files.length > 0 && (
          <ul className="file-list" aria-label="Selected files">
            {files.map((file) => (
              <li key={`${file.name}-${file.size}`}>
                <FileText size={18} aria-hidden="true" />
                <span className="file-name">{file.name}</span>
                <span className="muted">{formatBytes(file.size)}</span>
                <button
                  type="button"
                  className="icon-button icon-button-sm"
                  aria-label={`Remove ${file.name}`}
                  onClick={() => setFiles((current) => current.filter((item) => item !== file))}
                >
                  <X size={16} />
                </button>
              </li>
            ))}
          </ul>
        )}

        <div className="field">
          <label htmlFor="course-title">Course name</label>
          <input
            id="course-title"
            className="input"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder={files[0] ? files[0].name.replace(/\.pdf$/i, '') : 'e.g. Cell Biology'}
            maxLength={160}
            autoComplete="off"
          />
          <span className="field-hint">Optional. If you leave it empty, the first file name is used.</span>
        </div>

        {error && <Banner tone="error">{error}</Banner>}

        <div className="form-footer">
          <span className="muted">{files.length ? `${files.length} PDF${files.length === 1 ? '' : 's'} · ${formatBytes(totalSize)}` : 'No files yet'}</span>
          <button type="submit" className="button button-primary button-lg" disabled={!files.length}>
            Create course
          </button>
        </div>
      </form>
    </>
  );
}
