import { Button } from '../Button';

export function Banner() {
  return (
    <section className="dw-banner">
      <h2>Building with React Native?</h2>
      <p>One npm package brings Python to both platforms. There is nothing to change in android/ or ios/.</p>
      <Button href="/react-native/" theme="brand">
        Read the docs
      </Button>
    </section>
  );
}
