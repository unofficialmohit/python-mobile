# python-mobile-tools

Adds Python packages to an iOS app that uses [python-mobile](https://github.com/unofficialmohit/python-mobile):

```bash
python-mobile sync
```

It reads `requirements.txt` in the current folder and creates `PythonPackages`, which Xcode and CocoaPods can use. The
[README](https://github.com/unofficialmohit/python-mobile#add-python-packages) explains each step.

For Android there is nothing to run: python-mobile's Gradle plugin uses this package during the build.

The second command, `python-mobile-tools`, builds python-mobile itself; see
[docs/DEVELOPMENT.md](https://github.com/unofficialmohit/python-mobile/blob/main/docs/DEVELOPMENT.md).
