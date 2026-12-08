export function Sidebar() {
  return (
    <aside>
      <a className="brand" href="#overview">
        <span>◉</span>tapo<span className="brand-light">monitor</span>
      </a>
      <p className="nav-label">YOUR HOME</p>
      <nav aria-label="Main navigation">
        <a href="#overview">
          ◫ <span>Overview</span>
        </a>
        <a href="#preview">
          ▣ <span>Live view</span>
        </a>
        <a href="#activity">
          ☷ <span>Activity history</span>
        </a>
      </nav>
      <div className="sidebar-bottom">
        <span className="privacy-icon">⌂</span>
        <strong>Local by design</strong>
        <p>
          No cloud connection.
          <br />
          No video recordings.
        </p>
      </div>
    </aside>
  );
}
