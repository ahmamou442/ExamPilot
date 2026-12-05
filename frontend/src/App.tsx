import { Fragment, useEffect, type ReactNode } from 'react';
import { Link, Route, Routes, useLocation } from 'react-router-dom';
import { AppLayout } from './components/AppLayout';
import { EmptyState } from './components/Feedback';
import { CoursePage } from './pages/CoursePage';
import { HomePage } from './pages/HomePage';
import { LearnPage } from './pages/LearnPage';
import { NewCoursePage } from './pages/NewCoursePage';
import { QuizPage } from './pages/QuizPage';

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [pathname]);
  return null;
}

// Gives each address its own fresh page, so nothing from the previous course,
// quiz or lesson (data, open dialogs, busy buttons) is left on screen.
function FreshPerAddress({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  return <Fragment key={pathname}>{children}</Fragment>;
}

export default function App() {
  return (
    <>
      <ScrollToTop />
      <Routes>
        {/* Focus pages: no sidebar. */}
        <Route path="/diagnostic/:id" element={<FreshPerAddress><QuizPage kind="diagnostic" /></FreshPerAddress>} />
        <Route path="/exam/:id" element={<FreshPerAddress><QuizPage kind="exam" /></FreshPerAddress>} />
        <Route path="/learn/:id/:concept" element={<FreshPerAddress><LearnPage /></FreshPerAddress>} />

        <Route path="/" element={<AppLayout><HomePage /></AppLayout>} />
        <Route path="/new" element={<AppLayout><NewCoursePage /></AppLayout>} />
        <Route path="/courses/:id" element={<AppLayout><FreshPerAddress><CoursePage /></FreshPerAddress></AppLayout>} />
        <Route
          path="*"
          element={
            <AppLayout>
              <EmptyState title="Page not found" action={<Link to="/" className="button button-primary">Go home</Link>}>
                This address doesn’t match any page.
              </EmptyState>
            </AppLayout>
          }
        />
      </Routes>
    </>
  );
}
