#include <limits.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#define NCURSESPP_IMPLEMENTATION
#include "ncursespp.h"

static int menu(void) {
    static const char *const items[] = {
        "1  Make a quick video", "2  Render a storyboard",
        "3  Check rendering tools", "4  Open FilmCraft editor", "5  Quit"
    };
    const int count = sizeof items / sizeof items[0];
    int selected = 0, result = -1;
    if (!initscr()) return -2;
    keypad(stdscr, TRUE);
    start_color();
    init_pair(1, COLOR_CYAN, COLOR_BLACK);
    for (;;) {
        erase();
        if (LINES >= 12 && COLS >= 36) {
            box_rounded(stdscr);
            attron(A_BOLD | COLOR_PAIR(1));
            mvaddstr(1, 2, "Vidterminal / ncurses++");
            attroff(A_BOLD | COLOR_PAIR(1));
            for (int i = 0; i < count; i++) {
                if (selected == i) attron(A_REVERSE);
                mvaddstr(3 + i, 3, items[i]);
                if (selected == i) attroff(A_REVERSE);
            }
            mvaddstr(9, 2, "Up/Down + Enter, 1-5, or q");
        } else if (COLS > 1) {
            mvaddnstr(0, 0, "Resize to 36x12, or press q.", COLS - 1);
        }
        refresh();
        int key = getch();
        if (key == KEY_UP) selected = (selected + count - 1) % count;
        else if (key == KEY_DOWN) selected = (selected + 1) % count;
        else if (key == '\n' || key == '\r' || key == KEY_ENTER) { result = selected; break; }
        else if (key >= '1' && key < '1' + count) { result = key - '1'; break; }
        else if (key == 'q' || key == 'Q' || key == 3 || key == 4 || key == ERR) break;
    }
    endwin();
    return result;
}

static int prompt(const char *label, char *buffer, int size) {
    for (;;) {
        fputs(label, stdout);
        fflush(stdout);
        if (!fgets(buffer, size, stdin)) return 0;
        size_t n = strlen(buffer);
        if (n && buffer[n - 1] == '\n') { buffer[n - 1] = '\0'; return 1; }
        int c = getchar();
        if (c == '\n' || c == EOF) return 1;
        do { c = getchar(); } while (c != '\n' && c != EOF);
        fprintf(stderr, "Input too long; enter at most %d bytes.\n", size - 1);
    }
}

int main(void) {
    if (!isatty(STDIN_FILENO) || !isatty(STDOUT_FILENO)) {
        fputs("Vidterminal TUI needs a terminal. Use vidterminal.py for scripts.\n", stderr);
        return 1;
    }
    char script[PATH_MAX];
    ssize_t length = readlink("/proc/self/exe", script, sizeof script - 1);
    if (length < 0 || (size_t)length >= sizeof script - 1) {
        fputs("Could not locate Vidterminal next to its launcher.\n", stderr);
        return 1;
    }
    script[length] = '\0';
    char *name = strrchr(script, '/');
    if (!name || (size_t)(name + 1 - script) + sizeof "vidterminal.py" > sizeof script) return 1;
    strcpy(name + 1, "vidterminal.py");
    int action = menu();
    if (action == -2) { fputs("Could not start ncurses++.\n", stderr); return 1; }
    if (action == -1 || action == 4) return 0;
    char title[4096], say[4096] = "--say=", lang[24] = "--lang=", output[PATH_MAX + 6] = "--out=";
    char *args[10] = {"python3", script, NULL};
    int argc = 3;
    if (action == 0) {
        args[2] = "make";
        if (!prompt("Title (empty to cancel): ", title, sizeof title) || !*title) return 0;
        if (!prompt("Narration (optional): ", say + 6, sizeof say - 6)) return 0;
        if (say[6]) {
            args[argc++] = say;
            if (!prompt("Language code [en]: ", lang + 7, sizeof lang - 7)) return 0;
            if (lang[7]) args[argc++] = lang;
        }
    } else if (action == 1) {
        args[2] = "render";
        if (!prompt("Storyboard path (empty to cancel): ", title, sizeof title) || !*title) return 0;
        if (!strcmp(title, "-")) {
            fputs("Use a storyboard file in the TUI; the CLI supports stdin.\n", stderr);
            return 1;
        }
    } else if (action == 2) {
        args[2] = "doctor";
    } else {
        args[2] = "filmcraft-ui";
        if (!prompt("FilmCraft project path (empty for a new session): ", title, sizeof title)) return 0;
        if (*title) {
            if (title[0] == '-') {
                fputs("Use an absolute path or start the path with ./\n", stderr);
                return 1;
            }
            args[argc++] = title;
        }
    }
    if (action < 2) {
        if (!prompt("Output path [out.mp4]: ", output + 6, sizeof output - 6)) return 0;
        if (output[6]) args[argc++] = output;
        args[argc++] = "--";
        args[argc++] = title;
    }
    args[argc] = NULL;
    execvp(args[0], args);
    perror("Could not start python3");
    return 1;
}
