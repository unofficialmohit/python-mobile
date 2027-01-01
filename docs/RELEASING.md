# Releasing

A release is made on GitHub, never on somebody's computer. One workflow builds everything, tests it like every other
change, and publishes it only if all of that passed.

## What happens by itself

Every six hours, [`update.yml`](../.github/workflows/update.yml) looks for a new patch version of Python. When
python.org has published all files we use, it starts a release with the next minor version.

- The release checks that the files carry the signature of Python's release manager.
- If a job fails, nothing is published. An issue names the job, and no new try starts while that issue is open.
- If GitHub has no free Mac, the job is started again by itself, up to four times. If that doesn't help, nothing is
  published, and the next look, six hours later, starts again.
- The first release is always made by hand. Until then, `update.yml` publishes nothing.
- For a new series such as 3.16, it only opens an issue. That needs a new major version and work by hand.

## Make a release by hand

On GitHub, choose Actions > Release > Run workflow, on the branch `main`:

| Field | Meaning |
| --- | --- |
| `version` | `patch` for a fix or newer packages, `minor`, `major`, or an exact version such as `1.0.0` |
| `python` | Only for another Python version, such as `3.15.4` |
| `publish` | Without it, this is a rehearsal: it builds and tests everything and keeps the files at the run's page |

Whatever `CHANGELOG.md` lists under "Unreleased" becomes the text of the release. A release without any news is refused.

## Where the files go

| Place | What | Used by |
| --- | --- | --- |
| Release on GitHub | Python for iOS as two zip files (Swift Package Manager, CocoaPods), our compiled packages, a copy of the Android library and its Gradle plugin, and `release.json`, which describes the release | iOS apps; `requirements.txt` on both platforms; React Native apps that can't reach Maven Central; python-mobile-react-native, which moves to a new release with `release.json` |
| `Specs/` on `main` | One `.podspec` per version | CocoaPods, for which this repository is the index |
| Maven Central | The Android library and its Gradle plugin | Android apps |
| PyPI | `python-mobile-tools`, with the command `python-mobile` | iOS developers, and the Gradle plugin |

The order matters. First come the steps that can be undone: a draft on GitHub, and an upload that Maven Central only
checks. Then the files become public, each after the ones it needs: PyPI, GitHub, Maven Central.

**If the publishing stops halfway:** a version that is public somewhere can't be replaced. Finish the missing steps by
hand if they are few, otherwise repair the cause and release the next patch version.

## Set it up once

1. **Maven Central:** sign in at [central.sonatype.com](https://central.sonatype.com) with the GitHub account
   `unofficialmohit`. That gives you the namespace `io.github.unofficialmohit`. Then create a user token.
2. **A signing key for Maven Central,** which has to be on a public key server. Maven Central's guide only shows RSA
   keys, and it can't check signatures of subkeys, which this command doesn't create:

   ```bash
   brew install gnupg
   gpg --quick-generate-key "python-mobile" rsa4096 sign never   # leave the passphrase empty
   gpg --keyserver keyserver.ubuntu.com --send-keys <the long number it prints>
   gpg --armor --export-secret-keys "python-mobile"              # the text for MAVEN_SIGNING_KEY
   ```

3. **PyPI:** under Publishing, add a pending publisher for the project `python-mobile-tools`: owner `unofficialmohit`,
   repository `python-mobile`, workflow `release.yml`, environment `release`. There is no password to store.
4. **GitHub,** in the repository's settings:
   - Under Environments, create `release` and allow only the branch `main`. Give it the secrets
     `MAVEN_CENTRAL_USERNAME`, `MAVEN_CENTRAL_PASSWORD` (the two parts of the token) and `MAVEN_SIGNING_KEY`.
   - Under General > Releases, turn on immutable releases. Then nobody can change published files, us included.
   - If `main` gets protection rules, let GitHub Actions push to it: a release adds its own commit.
5. **React Native** (optional): [python-mobile-react-native](https://github.com/unofficialmohit/python-mobile-react-native)
   builds itself again after every change here. It looks for changes every half hour. To start it at once, create a
   fine-grained token for that repository with read and write access to its contents, and store it here under
   Secrets and variables > Actions as `REACT_NATIVE_TOKEN`.

6. **The website:** it needs the organization `python-mobile` with the public repository `python-mobile.github.io`.
   Create a key with `ssh-keygen -t ed25519 -N '' -f key`. Add `key.pub` to that repository as a deploy key with write
   access, and the text of `key` to this one as the secret `WEBSITE_DEPLOY_KEY`. Without it, `website.yml` only builds.

## Keep the watcher running

GitHub turns off schedules in a public repository that had no activity for 60 days, and every commit starts that time
again. New Python patches come about every two months, so this can happen just before one. If nothing was committed for
a while, look at the page of `update.yml` under Actions: a button there turns it on again.
