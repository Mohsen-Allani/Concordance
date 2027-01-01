import { Component } from 'react';
import { AlertOctagon, Home, RotateCw } from 'lucide-react';

/* A display error shows a clear message instead of a blank page. Reset on each page change. */
export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    console.error('Display error:', error, info?.componentStack);
  }

  componentDidUpdate(prev) {
    if (this.state.error && prev.resetKey !== this.props.resetKey) {
      this.setState({ error: null });
    }
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="crash">
        <div className="crash-card">
          <span className="crash-icon">
            <AlertOctagon size={26} />
          </span>
          <h1>This page could not be displayed</h1>
          <p>Something went wrong in the interface. Your data is not affected.</p>
          <code>{String(this.state.error?.message || this.state.error)}</code>
          <div className="crash-actions">
            <button className="btn btn-secondary btn-md" onClick={() => (window.location.href = '/')}>
              <Home size={16} /> Home
            </button>
            <button className="btn btn-primary btn-md" onClick={() => window.location.reload()}>
              <RotateCw size={16} /> Reload the page
            </button>
          </div>
        </div>
      </div>
    );
  }
}
