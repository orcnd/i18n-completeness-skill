import {Nav} from '@/components/Nav';
import {Hero} from '@/components/Hero';
import {Pricing} from '@/components/Pricing';
import {Footer} from '@/components/Footer';

export default function Home() {
  return (
    <>
      <Nav />
      <Hero />
      <Pricing price="$29" seats={5} />
      <Footer />
    </>
  );
}
