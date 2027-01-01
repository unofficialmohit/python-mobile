import { useFrontmatter } from '@rspress/core/runtime';
import { Link } from '@rspress/core/theme-original';
import Box from 'pixelarticons/svg/package.svg';
import Code from 'pixelarticons/svg/code.svg';
import Cpu from 'pixelarticons/svg/cpu.svg';
import Download from 'pixelarticons/svg/download.svg';
import Shield from 'pixelarticons/svg/shield.svg';
import Zap from 'pixelarticons/svg/zap.svg';

const ICONS: Record<string, string> = {
  box: Box,
  code: Code,
  cpu: Cpu,
  download: Download,
  shield: Shield,
  zap: Zap,
};

export function HomeFeature() {
  const { features } = useFrontmatter().frontmatter;
  return (
    <section className="dw-features">
      {features?.map(({ icon, title, details, link }) => (
        <Link key={title} href={link} className="dw-card">
          <span
            className="dw-card__icon"
            style={{ maskImage: `url("${ICONS[icon]}")` }}
            aria-hidden="true"
          />
          <h2>{title}</h2>
          <p>{details}</p>
        </Link>
      ))}
    </section>
  );
}
