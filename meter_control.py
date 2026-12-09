import tempfile
from pathlib import Path

from jointscan.meter import PayloadMeter


def main():
    with tempfile.TemporaryDirectory(prefix='tunnel-meter-control-') as temporary:
        segment = Path(temporary) / 'fixture.raw'
        with segment.open('w+b', buffering=0) as descriptor:
            descriptor.write(bytes(524288))
            meter = PayloadMeter(Path(temporary))
            assert meter.current() == 524288
            segment.unlink()
            assert meter.current() == 524288
            print('Unlinked in-use payload remains charged: 524288 bytes', flush=True)
        assert meter.current() == 0 and meter.peak() == 524288
        print('Closing retained descriptor releases the measured byte charge', flush=True)


if __name__ == '__main__':
    main()
