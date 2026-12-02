// jeryl-os-fetch: copy iPhone Screen Time data out of the Mac's Biome store.
//
// This is the ONLY program that needs Full Disk Access, so it is deliberately
// minimal: it takes no arguments, reads no config, and runs no other programs.
// It copies exactly two things, with paths fixed at compile time:
//
//   ~/Library/Biome/streams/restricted/App.InFocus/remote/  ->  <repo>/raw/remote/
//   ~/Library/Biome/sync/sync.db                            ->  <repo>/raw/sync.db
//
// Files are only copied when new or changed (size or mtime differ), each via a
// temp file + rename so readers never see a half-written file. Files deleted
// from Biome are kept in raw/, so nothing is lost if parsing runs much later.
//
// macOS ties the Full Disk Access grant to this exact binary: if it is modified
// or rebuilt, the grant stops applying and it must be granted again.
//
// Built by launchd/install.sh with -DRAW_DIR="<repo>/raw".
#include <copyfile.h>
#include <errno.h>
#include <fts.h>
#include <limits.h>
#include <pwd.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#ifndef RAW_DIR
#error "compile with -DRAW_DIR=\"/abs/path/to/raw\""
#endif

static int copied, skipped, failed;

static int same_file(const struct stat *a, const char *dst) {
    struct stat b;
    if (stat(dst, &b) != 0) return 0;
    return a->st_size == b.st_size &&
           a->st_mtimespec.tv_sec == b.st_mtimespec.tv_sec &&
           a->st_mtimespec.tv_nsec == b.st_mtimespec.tv_nsec;
}

// Copy one file atomically, preserving mtime (so the parser can skip it later).
static void copy_one(const char *src, const struct stat *st, const char *dst) {
    if (same_file(st, dst)) { skipped++; return; }
    char tmp[PATH_MAX];
    if (snprintf(tmp, sizeof tmp, "%s.tmp-fetch", dst) >= (int)sizeof tmp) { failed++; return; }
    if (copyfile(src, tmp, NULL, COPYFILE_DATA | COPYFILE_STAT) != 0 || rename(tmp, dst) != 0) {
        fprintf(stderr, "copy failed: %s: %s\n", src, strerror(errno));
        unlink(tmp);
        failed++;
        return;
    }
    copied++;
}

static void copy_tree(const char *src_root, const char *dst_root) {
    char *roots[] = {(char *)src_root, NULL};
    FTS *fts = fts_open(roots, FTS_PHYSICAL | FTS_NOCHDIR, NULL);
    if (!fts) { perror("fts_open"); failed++; return; }
    size_t n = strlen(src_root);
    FTSENT *e;
    while ((e = fts_read(fts)) != NULL) {
        char dst[PATH_MAX];
        if (snprintf(dst, sizeof dst, "%s%s", dst_root, e->fts_path + n) >= (int)sizeof dst) {
            failed++;
            continue;
        }
        switch (e->fts_info) {
            case FTS_D:
                if (mkdir(dst, 0700) != 0 && errno != EEXIST) { perror(dst); failed++; }
                break;
            case FTS_F:
                copy_one(e->fts_path, e->fts_statp, dst);
                break;
            case FTS_DNR: case FTS_ERR: case FTS_NS:
                fprintf(stderr, "cannot read %s: %s\n", e->fts_path, strerror(e->fts_errno));
                failed++;
                break;
            default:  // symlinks, etc.: ignore
                break;
        }
    }
    fts_close(fts);
}

int main(void) {
    struct passwd *pw = getpwuid(getuid());  // not $HOME: don't trust the environment
    if (!pw) { fprintf(stderr, "cannot find home directory\n"); return 1; }

    char stamp[32];
    time_t now = time(NULL);
    strftime(stamp, sizeof stamp, "%Y-%m-%d %H:%M:%S", localtime(&now));

    char src[PATH_MAX], db[PATH_MAX];
    snprintf(src, sizeof src, "%s/Library/Biome/streams/restricted/App.InFocus/remote", pw->pw_dir);
    snprintf(db, sizeof db, "%s/Library/Biome/sync/sync.db", pw->pw_dir);

    if (access(src, R_OK) != 0) {
        printf("%s fetch FAILED: cannot read Biome (%s). Grant Full Disk Access to this binary.\n",
               stamp, strerror(errno));
        return 1;
    }
    mkdir(RAW_DIR, 0700);
    copy_tree(src, RAW_DIR "/remote");

    struct stat st;
    if (stat(db, &st) == 0) copy_one(db, &st, RAW_DIR "/sync.db");

    printf("%s fetch %s: %d copied, %d unchanged, %d failed\n",
           stamp, failed ? "PARTIAL" : "ok", copied, skipped, failed);
    return failed ? 1 : 0;
}
