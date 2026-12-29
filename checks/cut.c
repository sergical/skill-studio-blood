// Stops a run in the middle of its writes, for checks/cuts.py. Loaded into the program, it numbers every
// call that changes the disk: a file opened to make or write it, each write to a file and each flush, a
// file cut short, cloned or given other bits, a new folder, a link, a second name, a move, a removal, and the
// start of another program that changes bits. It adds a line to the file CUT_LOG for each. At call
// CUT_AT it does what CUT_HOW says: "after" makes the call and kills the run, "fail" refuses the call,
// "tear" writes half the bytes and kills the run, "before" runs the command CUT_RUN and then makes the call and goes on. It then adds the line "fired". A flush is counted, and
// may be the stop or be refused, but is not passed on to the disk: no check here cuts the power, a kill
// loses nothing the system already holds, and the flushes are what takes the time.
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

int fclonefileat(int, int, const char *, int);
int renamex_np(const char *, const char *, unsigned int);

static int count;
static void say(const char *line) {
    const char *log = getenv("CUT_LOG");
    int fd = log ? open(log, O_WRONLY | O_CREAT | O_APPEND, 0600) : -1;
    if (fd >= 0) { write(fd, line, strlen(line)); close(fd); }
}
// Counts one call, and says what to do with it: 0 go on, 'a' kill after it, 'f' refuse it, 't' tear it.
static int at(const char *call, const char *what) {
    char line[1200];
    const char *n = getenv("CUT_AT"), *how = getenv("CUT_HOW");
    snprintf(line, sizeof line, "%d %s %s\n", ++count, call, what ? what : "");
    say(line);
    if (!n || atoi(n) != count) return 0;
    if (how && how[0] == 'b') { unsetenv("CUT_AT"); say("fired\n"); system(getenv("CUT_RUN")); return 0; }
    return how ? how[0] : 'a';
}
static void fired(int kill_now) { say("fired\n"); if (kill_now) kill(getpid(), SIGKILL); }
static int is_file(int fd) { struct stat st; return fd > 2 && fstat(fd, &st) == 0 && S_ISREG(st.st_mode); }

#define CUT(call, what, real) { int how = at(call, what); if (how == 'f') { fired(0); errno = EIO; return -1; } int r = real; if (how) fired(1); return r; }
#define HOOK(x) __attribute__((used, section("__DATA,__interpose"))) static void *hook_##x[] = { (void *)my_##x, (void *)x };

static int my_open(const char *p, int flags, ...) {
    va_list ap; va_start(ap, flags); int mode = va_arg(ap, int); va_end(ap);
    if (!(flags & (O_CREAT | O_TRUNC | O_WRONLY | O_RDWR | O_APPEND))) return open(p, flags, mode);
    CUT("open", p, open(p, flags, mode))
}
static int my_openat(int d, const char *p, int flags, ...) {
    va_list ap; va_start(ap, flags); int mode = va_arg(ap, int); va_end(ap);
    if (!(flags & (O_CREAT | O_TRUNC | O_WRONLY | O_RDWR | O_APPEND))) return openat(d, p, flags, mode);
    CUT("openat", p, openat(d, p, flags, mode))
}
static ssize_t my_write(int fd, const void *b, size_t n) {
    if (!is_file(fd)) return write(fd, b, n);
    int how = at("write", "");
    if (how == 'f') { fired(0); errno = EIO; return -1; }
    ssize_t r = write(fd, b, how == 't' ? n / 2 : n);
    if (how) fired(1);
    return r;
}
static int my_fcntl(int fd, int cmd, ...) {
    va_list ap; va_start(ap, cmd); long arg = va_arg(ap, long); va_end(ap);
    if (cmd != F_FULLFSYNC && cmd != F_BARRIERFSYNC) return fcntl(fd, cmd, arg);
    CUT("flush", "", 0)
}
static int my_fsync(int fd) CUT("fsync", "", 0)
static int my_ftruncate(int fd, off_t n) CUT("ftruncate", "", ftruncate(fd, n))
static int my_fchmod(int fd, mode_t m) CUT("fchmod", "", fchmod(fd, m))
static int my_fclonefileat(int s, int d, const char *p, int f) CUT("clone", p, fclonefileat(s, d, p, f))
static int my_link(const char *a, const char *b) CUT("link", b, link(a, b))
static int my_symlink(const char *a, const char *b) CUT("symlink", b, symlink(a, b))
static int my_mkdir(const char *p, mode_t m) CUT("mkdir", p, mkdir(p, m))
static int my_mkdirat(int d, const char *p, mode_t m) CUT("mkdirat", p, mkdirat(d, p, m))
static int my_rename(const char *a, const char *b) CUT("rename", b, rename(a, b))
static int my_renameat(int x, const char *a, int y, const char *b) CUT("renameat", b, renameat(x, a, y, b))
static int my_renamex_np(const char *a, const char *b, unsigned int f) CUT(f & RENAME_SWAP ? "exchange" : "rename", b, renamex_np(a, b, f))
static int my_rmdir(const char *p) CUT("rmdir", p, rmdir(p))
static int my_unlink(const char *p) CUT("unlink", p, unlink(p))
static int my_unlinkat(int d, const char *p, int f) CUT("unlinkat", p, unlinkat(d, p, f))
static int my_posix_spawnp(pid_t *pid, const char *file, const posix_spawn_file_actions_t *fa, const posix_spawnattr_t *sa, char *const argv[], char *const env[]) {
    if (strcmp(file, "chmod") != 0) return posix_spawnp(pid, file, fa, sa, argv, env);
    int how = at("chmod", argv[1] ? argv[1] : "");
    if (how == 'f') { fired(0); return EIO; }
    int r = posix_spawnp(pid, file, fa, sa, argv, env);
    if (how) fired(1);
    return r;
}
HOOK(open) HOOK(openat) HOOK(write) HOOK(fcntl) HOOK(fsync) HOOK(ftruncate) HOOK(fchmod) HOOK(fclonefileat) HOOK(link) HOOK(symlink) HOOK(mkdir) HOOK(mkdirat)
HOOK(rename) HOOK(renameat) HOOK(renamex_np) HOOK(rmdir) HOOK(unlink) HOOK(unlinkat) HOOK(posix_spawnp)
