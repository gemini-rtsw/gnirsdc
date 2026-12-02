# RPMs for the two GNIRS detector-controller VME crates, built from this repo
# by the gemini-rtsw-ci pipeline (REL-5058):
#
#   gnirsdc-1-vme  DC1 ngnirsdc1 10.2.2.83  MVME2700, vxWorks 5.4.2
#                  coadder + DHS, no iocCore; built from ppc/ against GEM7
#   gnirsdc-2-vme  DC2 ngnirsdc2 10.2.2.84  MVME162, vxWorks 5.2, EPICS 3.12.2
#                  GEM5; built from the top level, plus its frozen kernel
#
# One build, two packages, so each crate can be upgraded or rolled back on its
# own. Both install at production's paths through its DC selector links, so
# the crates' boot parameters keep their startup-script lines; only the boot
# host changes (to mkotcsbootv2-lv1).

# The crates load these objects as data over NFS; nothing here runs on the
# build host, so skip the host-side post-processing and debug packages.
%global _build_id_links none
%global __os_install_post %{nil}
%global debug_package %{nil}
%global _binaries_in_noarch_packages_terminate_build 0

# Build values come from tools/linux-build/build.conf, the same file the
# setup scripts read, so the spec cannot disagree with a local build.
%define buildconf() %(. tools/linux-build/build.conf 2>/dev/null && echo $%1)
%global dc1 %{buildconf DC1_DEPLOY}
%global dc2 %{buildconf DC2_DEPLOY}
%if "%{dc1}" == ""
%{error:tools/linux-build/build.conf not readable -- rpmbuild must run from the repository root}
%endif

# CONFIG SUB-REPO. The WCS files DC2 loads from %%{dc2}/data
# (initWcsCad.c: data/gnirs_<port>_<camera>.wcs, data/aognirs_*.wcs) are the
# only files operations edit there. They and their dated backups live in
# github.com/gemini-rtsw/gnirsdc-config, checked out at gnirsdc-config/. They
# are NOT owned by gnirsdc-2-vme: defaults go to data.dist/, %%posttrans copies
# one into data/ only where data/ has none, and data/ becomes a git work tree
# of gnirsdc-config on first install. An install or upgrade never overwrites
# a WCS file. Same pattern as gnirscc and gmoscc.
# History source for the shipped repo (the source tarball has no .git):
%{!?cfgrepo:%global cfgrepo %(pwd)/gnirsdc-config}
%global cfgremote git@github.com:gemini-rtsw/gnirsdc-config.git

%define git_hash %(if [ -n "$GIT_HASH" ]; then echo "$GIT_HASH"; else git rev-parse --short HEAD 2>/dev/null || echo nogit; fi)

Name:           gnirsdc
Version:        1.13
Release:        1.git%{git_hash}%{?dist}
Summary:        GNIRS detector controller VME crate software (DC1 and DC2)
License:        Gemini Observatory (org-internal)
Source0:        %{name}-%{version}.tar.gz
AutoReqProv:    no
BuildArch:      noarch

# DC1: GEM7 / Tornado 2.0 ppc604, DHS headers -- the hrwfs toolchain.
BuildRequires:  gem-tornado20-linux = 2.0.2-1%{?dist}
BuildRequires:  gem-epics3134gem7 = 3.13.4-1%{?dist}
BuildRequires:  hrwfs-dhs-vxlibs = 0.16-1%{?dist}
# DC2: GEM5 / vxWorks 5.2b with ANL's Linux 68k gcc -- the gnirscc toolchain.
BuildRequires:  gem-vxworks52-linux = 5.2b-1%{?dist}
BuildRequires:  gem-epics3122gem5 = 3.12.2-1%{?dist}
BuildRequires:  gem5-deplibs = 2026.10.08-1%{?dist}
# Host side: applSetup (perl for GEM7, csh for 3.12), and a 32-bit gcc for
# DC2's state-notation compiler (tools/linux-build/snc-1.9.2).
BuildRequires:  make, gcc, perl, tcsh, sed, file, findutils, diffutils
BuildRequires:  glibc-devel(x86-32)
# The config sub-repo is shipped as a shallow git clone (see %%build).
BuildRequires:  git, tar, gzip

%description
GNIRS detector controller software for its two VME crates. This source
package builds gnirsdc-1-vme (DC1) and gnirsdc-2-vme (DC2).

%package -n gnirsdc-1-vme
Summary:        GNIRS DC1 (ngnirsdc1) coadder/DHS crate software, vxWorks 5.4 ppc604
Requires:       hrwfs-dhs-vxlibs
# The mv2700-niri kernel DC1 boots.
Requires:       gem-vxworks-tornado20 >= 2.0.2

%description -n gnirsdc-1-vme
The coadder, DHS client and RPC server that DC1 loads at boot, with its
generated startup and local scripts and DHS startup file, installed under
%{dc1}.

%package -n gnirsdc-2-vme
Summary:        GNIRS DC2 (ngnirsdc2) EPICS 3.12 IOC software, vxWorks 5.2 mv162
Requires:       gem5-epics-runtime
Requires:       gem5-deplibs

%description -n gnirsdc-2-vme
The GNIRS DC EPICS IOC that DC2 loads at boot: objects, generated startup and
local scripts, databases and display files, the transputer network files
(tpSource), installed under %{dc2}; and DC2's frozen vxWorks 5.2 kernel under
/gemini/gnirs/vw/mv162. The WCS files are seeded from gnirsdc-config and
never overwritten; data/ is a git work tree of gnirsdc-config.

%package devel
Summary:        Build environment for gnirsdc development images
Requires:       gem-tornado20-linux, gem-epics3134gem7, hrwfs-dhs-vxlibs
Requires:       gem-vxworks52-linux, gem-epics3122gem5, gem5-deplibs
Requires:       make, gcc, perl, tcsh, sed, file, findutils, diffutils
Requires:       glibc-devel(x86-32)

%description devel
Pulls the pinned gnirsdc build dependencies into a dev container. No files.

%prep
%setup -q

%build
# Exactly what a developer runs: each tree's Makefile runs its setup script
# when needed, then the checks fail the build on anything that would be silent
# here and fatal at the crate.
make -C ppc
make
./tools/linux-build/check-build.sh

# Config sub-repo: a shallow clone at the pinned submodule commit, on main,
# tracking origin/main (as gnirscc and gmoscc ship theirs). CI checks out
# submodules at depth 1; on a host that reaches GitHub, git fetch --unshallow
# gets the rest of the history.
[ -f gnirsdc-config/gnirs_1_long.wcs ] || { echo "ERROR: gnirsdc-config/ is empty -- git submodule update --init" >&2; exit 1; }
pin=$(git -c safe.directory='*' -C "%{cfgrepo}" rev-parse HEAD)
rm -rf config-repo
git -c safe.directory='*' clone -q --depth 1 --no-local "file://%{cfgrepo}" config-repo
git -C config-repo config remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*'
git -C config-repo checkout -q -B main
git -C config-repo update-ref refs/remotes/origin/main HEAD
git -C config-repo branch -q --set-upstream-to=origin/main main
git -C config-repo remote set-url origin %{cfgremote}
git -C config-repo config core.sharedRepository world
[ "$(git -C config-repo rev-parse HEAD)" = "$pin" ] || { echo "ERROR: config-repo is not at the submodule pin $pin" >&2; exit 1; }
# The source tarball (gemini-rtsw-ci build_rpm.sh: find -name '.git*' -prune)
# drops .gitignore, so compare without it; the shipped repo still has it.
diff -r -x .git -x .gitignore config-repo gnirsdc-config || { echo "ERROR: gnirsdc-config files differ from commit $pin" >&2; exit 1; }
[ -f config-repo/.gitignore ] || { echo "ERROR: config-repo lost .gitignore" >&2; exit 1; }
tar -C config-repo -czf config-repo.tar.gz .

%install
rm -rf $RPM_BUILD_ROOT

# DC1
D=$RPM_BUILD_ROOT%{dc1}
mkdir -p $D/bin $D/data
cp -a ppc/bin/ppc604 $D/bin/
cp -a ppc/data/* $D/data/
rm -f $D/bin/ppc604/Distfile*

# DC2
D=$RPM_BUILD_ROOT%{dc2}
mkdir -p $D/bin/mv162
# Only what DC2 boots: the objects and the startup/local scripts. The other
# startup.* variants macTest generates (arthur, romeo, EPICS, ...) are old
# per-crate leftovers that cd into the build directory.
cp -a bin/mv162/*.o bin/mv162/startup bin/mv162/local $D/bin/mv162/
cp -a data tpSource RELEASE.NOTES $D/
# WCS files leave the payload. Every one in data/ must exist in
# gnirsdc-config, or a fresh install would have nothing to seed it from; the
# default shipped in data.dist/ is gnirsdc-config's (production's) copy.
mkdir -p $D/data.dist
for f in $D/data/*.wcs; do
    n=$(basename "$f")
    [ -f "gnirsdc-config/$n" ] || { echo "ERROR: $n is in data/ but not in gnirsdc-config" >&2; exit 1; }
    rm -f "$f"
    cp -p "gnirsdc-config/$n" "$D/data.dist/$n"
done
[ -n "$(ls $D/data.dist)" ] || { echo "ERROR: no WCS files found for data.dist" >&2; exit 1; }
install -Dpm 0644 config-repo.tar.gz $RPM_BUILD_ROOT%{_datadir}/gnirsdc-2-vme/config-repo.tar.gz

K=$RPM_BUILD_ROOT/gemini/gnirs/vw/mv162
mkdir -p $K
cp -p kernel/mv162/vxWorks kernel/mv162/vxWorks.sym $K/

%pretrans -n gnirsdc-2-vme
# Up to 1.13-1.git18dad4e gnirsdc-2-vme OWNED data/*.wcs. On the upgrade that
# stops owning them, rpm installs the new package and then erases the old
# one's files that nothing owns any more -- i.e. deletes the live WCS files,
# after %%post and before %%posttrans. Stash them here so %%posttrans can put
# them back. An existing stash (interrupted earlier run) is kept: it may hold
# the only copy. Never fails the transaction.
d=%{dc2}/data
s=%{dc2}/.tuned-stash
if [ -d "$d" ]; then
    mkdir -p "$s" 2>/dev/null && \
    for f in "$d"/*.wcs; do
        [ -f "$f" ] || continue
        [ -e "$s/$(basename "$f")" ] || cp -p "$f" "$s/" || :
    done
fi
exit 0

%post -n gnirsdc-2-vme
# data/ is root's and git refuses repos owned by someone else; allow this one.
# Only if git is installed: the package does not require it.
if command -v git >/dev/null 2>&1; then
    git config --system --get-all safe.directory 2>/dev/null | grep -qx '%{dc2}/data' || \
        git config --system --add safe.directory '%{dc2}/data' || :
fi
:

%posttrans -n gnirsdc-2-vme
# Runs after the old package's files were erased. Strictly additive: an
# existing file in data/ is never touched. Never fails the install.
d=%{dc2}/data
s=%{dc2}/.tuned-stash
# 1. Put back live WCS files the owned->unowned upgrade deleted.
if [ -d "$s" ]; then
    ok=1
    for f in "$s"/*; do
        [ -f "$f" ] || continue
        n=$(basename "$f")
        [ -e "$d/$n" ] || cp -p "$f" "$d/$n" || ok=0
    done
    if [ $ok = 1 ]; then rm -rf "$s"; else
        echo "gnirsdc-2-vme: WARNING: could not restore all WCS files; copies kept in $s" >&2; fi
fi
# 2. Seed defaults only where data/ still has none (fresh install).
for f in %{dc2}/data.dist/*; do
    [ -f "$f" ] || continue
    n=$(basename "$f")
    [ -e "$d/$n" ] || cp -p "$f" "$d/$n" || :
done
# 2b. WCS files are edited in place by operations from their own accounts
#     (and from the consoles, as the crates' NFS user). Mode only; content is
#     never touched. Every install, so files restored from the stash (root
#     0644 under the old package) get it too.
for f in %{dc2}/data.dist/*; do
    [ -f "$f" ] || continue
    [ -f "$d/$(basename "$f")" ] && chmod 0666 "$d/$(basename "$f")" || :
done
# 3. First install only: make data/ a git work tree of gnirsdc-config. Repo
#    files missing from data/ (dated backups) are copied in; .git goes in
#    last, so a half-done run leaves none and the next install retries.
tb=%{_datadir}/gnirsdc-2-vme/config-repo.tar.gz
if [ -d "$d" ] && [ ! -e "$d/.git" ] && [ -r "$tb" ]; then
    t=$(mktemp -d "%{dc2}/.config-repo.XXXXXX" 2>/dev/null) || t=
    if [ -n "$t" ] && [ -d "$t" ] && tar -xzf "$tb" -C "$t" --no-same-owner; then
        (cd "$t" && find . -path ./.git -prune -o -type f -print) | while IFS= read -r f; do
            f=${f#./}
            if [ ! -e "$d/$f" ] && [ ! -L "$d/$f" ]; then
                mkdir -p "$(dirname "$d/$f")" && cp -p "$t/$f" "$d/$f"
            fi
        done
        if chmod -R a+rwX "$t/.git" && mv "$t/.git" "$d/.git"; then
            echo "gnirsdc-2-vme: $d is now a git work tree of gnirsdc-config (git status there)" >&2
        else
            echo "gnirsdc-2-vme: WARNING: could not set up $d/.git; the IOC files are unaffected" >&2
        fi
    else
        echo "gnirsdc-2-vme: WARNING: could not unpack $tb; the IOC files are unaffected" >&2
    fi
    [ -n "$t" ] && rm -rf "$t"
fi
exit 0

%files -n gnirsdc-1-vme
%defattr(-,root,root,-)
%{dc1}

%files -n gnirsdc-2-vme
%defattr(-,root,root,-)
%dir %{dc2}
%{dc2}/RELEASE.NOTES
%{dc2}/bin
%{dc2}/tpSource
%{dc2}/data.dist
# Operations edit the WCS files from their own accounts and keep dated
# backups beside them, so data/ itself must be writable by anyone.
%dir %attr(0777,root,root) %{dc2}/data
%{dc2}/data/*
%dir %{_datadir}/gnirsdc-2-vme
%{_datadir}/gnirsdc-2-vme/config-repo.tar.gz
/gemini/gnirs/vw/mv162

%files devel

%changelog
* Tue Dec 01 2026 Hawi Stecher <hawi.stecher@noirlab.edu> - 1.13-1
- gnirsdc-2-vme: WCS files come from the gnirsdc-config sub-repo; seeded
  into data/ only if missing, never overwritten, mode 0666; data/ 0777 and a
  git work tree of gnirsdc-config. %%pretrans/%%posttrans keep the live WCS
  files across the upgrade from the release that owned them.

* Fri Oct 23 2026 Hawi Stecher <hawi.stecher@noirlab.edu> - 1.13-1
- Initial RPM packaging via the Linux cross-builds (REL-5058). DC1 is
  production's DC/V1-10/ppc plus the GNFR-75615 DhsConnect fix; DC2 is
  production's DC/V1-13 plus GNFR-75537. Every object exports and imports
  the same symbols as production. Re-homed to mkotcsbootv2-lv1.
