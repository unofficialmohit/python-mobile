import { SocialLinks } from '@rspress/core/theme-original';
import { useSite } from '@rspress/core/runtime';

export function HomeFooter() {
  const { socialLinks = [] } = useSite().site.themeConfig;
  return (
    <footer className="dw-footer">
      <p className="dw-footer__brand">
        <span className="dw-logo" aria-hidden="true" />
        python-mobile
      </p>
      <p className="dw-footer__note">
        MIT licence. Python is a trademark of the Python Software Foundation, which this project isn’t part of.
      </p>
      <SocialLinks socialLinks={socialLinks} />
      <p className="dw-footer__word" aria-hidden="true">
        python-mobile
      </p>
    </footer>
  );
}
