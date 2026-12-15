/*
 * aura-toplevel: exposes the labwc window list to the Aura panel.
 *
 * The daemon binds the wlr-foreign-toplevel-management protocol (labwc
 * implements it), prints a snapshot to stdout after every change and listens
 * on an abstract Unix socket for commands from the panel.
 *
 *   aura-toplevel                 run the bridge daemon
 *   aura-toplevel activate <id>   ask the compositor to focus a window
 *   aura-toplevel close <id>      ask the compositor to close a window
 *
 * Snapshot format on stdout (tab separated):
 *   BEGIN
 *   W <id> <flags> <title> <app_id>
 *   ...
 *   END
 * flags: first char 'a' when activated else '-', second char 'm' when
 * minimized else '-'.
 */

#define _GNU_SOURCE
#include <errno.h>
#include <poll.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

#include <wayland-client.h>

#include "protocol.h"

#define SOCKET_NAME "aura-toplevel"
#define TITLE_MAX 256
#define APP_ID_MAX 128

struct toplevel {
	struct wl_list link;
	struct zwlr_foreign_toplevel_handle_v1 *handle;
	uint32_t id;
	char title[TITLE_MAX];
	char app_id[APP_ID_MAX];
	bool activated;
	bool minimized;
};

static struct wl_list toplevels;
static struct wl_display *display;
static struct zwlr_foreign_toplevel_manager_v1 *manager;
static struct wl_seat *seat;
static uint32_t next_id = 1;
static bool dirty = true;

static void copy_sanitized(char *dst, size_t size, const char *src)
{
	size_t i = 0;
	if (src) {
		for (; src[i] != '\0' && i + 1 < size; i++) {
			unsigned char c = (unsigned char)src[i];
			dst[i] = (c == '\t' || c == '\n' || c == '\r') ? ' ' : (char)c;
		}
	}
	dst[i] = '\0';
}

static void handle_title(void *data, struct zwlr_foreign_toplevel_handle_v1 *handle, const char *title)
{
	struct toplevel *tl = data;
	(void)handle;
	copy_sanitized(tl->title, sizeof tl->title, title);
	dirty = true;
}

static void handle_app_id(void *data, struct zwlr_foreign_toplevel_handle_v1 *handle, const char *app_id)
{
	struct toplevel *tl = data;
	(void)handle;
	copy_sanitized(tl->app_id, sizeof tl->app_id, app_id);
	dirty = true;
}

static void handle_output_enter(void *data, struct zwlr_foreign_toplevel_handle_v1 *handle, struct wl_output *output)
{
	(void)data;
	(void)handle;
	(void)output;
}

static void handle_output_leave(void *data, struct zwlr_foreign_toplevel_handle_v1 *handle, struct wl_output *output)
{
	(void)data;
	(void)handle;
	(void)output;
}

static void handle_state(void *data, struct zwlr_foreign_toplevel_handle_v1 *handle, struct wl_array *states)
{
	struct toplevel *tl = data;
	uint32_t *state;
	(void)handle;

	tl->activated = false;
	tl->minimized = false;
	wl_array_for_each(state, states) {
		if (*state == ZWLR_FOREIGN_TOPLEVEL_HANDLE_V1_STATE_ACTIVATED)
			tl->activated = true;
		else if (*state == ZWLR_FOREIGN_TOPLEVEL_HANDLE_V1_STATE_MINIMIZED)
			tl->minimized = true;
	}
	dirty = true;
}

static void handle_done(void *data, struct zwlr_foreign_toplevel_handle_v1 *handle)
{
	(void)data;
	(void)handle;
	dirty = true;
}

static void handle_closed(void *data, struct zwlr_foreign_toplevel_handle_v1 *handle)
{
	struct toplevel *tl = data;
	(void)handle;
	zwlr_foreign_toplevel_handle_v1_destroy(tl->handle);
	wl_list_remove(&tl->link);
	free(tl);
	dirty = true;
}

static void handle_parent(void *data, struct zwlr_foreign_toplevel_handle_v1 *handle,
			  struct zwlr_foreign_toplevel_handle_v1 *parent)
{
	(void)data;
	(void)handle;
	(void)parent;
}

static const struct zwlr_foreign_toplevel_handle_v1_listener toplevel_listener = {
	.title = handle_title,
	.app_id = handle_app_id,
	.output_enter = handle_output_enter,
	.output_leave = handle_output_leave,
	.state = handle_state,
	.done = handle_done,
	.closed = handle_closed,
	.parent = handle_parent,
};

static void manager_toplevel(void *data, struct zwlr_foreign_toplevel_manager_v1 *mgr,
			     struct zwlr_foreign_toplevel_handle_v1 *handle)
{
	struct toplevel *tl;
	(void)data;
	(void)mgr;

	tl = calloc(1, sizeof *tl);
	if (!tl)
		return;
	tl->handle = handle;
	tl->id = next_id++;
	wl_list_insert(toplevels.prev, &tl->link);
	zwlr_foreign_toplevel_handle_v1_add_listener(handle, &toplevel_listener, tl);
	dirty = true;
}

static void manager_finished(void *data, struct zwlr_foreign_toplevel_manager_v1 *mgr)
{
	(void)data;
	(void)mgr;
	manager = NULL;
}

static const struct zwlr_foreign_toplevel_manager_v1_listener manager_listener = {
	.toplevel = manager_toplevel,
	.finished = manager_finished,
};

static void seat_capabilities(void *data, struct wl_seat *wl_seat, uint32_t capabilities)
{
	(void)data;
	(void)wl_seat;
	(void)capabilities;
}

static void seat_name(void *data, struct wl_seat *wl_seat, const char *name)
{
	(void)data;
	(void)wl_seat;
	(void)name;
}

static const struct wl_seat_listener seat_listener = {
	.capabilities = seat_capabilities,
	.name = seat_name,
};

static void registry_global(void *data, struct wl_registry *registry, uint32_t name,
			    const char *interface, uint32_t version)
{
	(void)data;

	if (strcmp(interface, zwlr_foreign_toplevel_manager_v1_interface.name) == 0) {
		uint32_t bind_version = version < 3 ? version : 3;
		manager = wl_registry_bind(registry, name,
					   &zwlr_foreign_toplevel_manager_v1_interface, bind_version);
		if (manager)
			zwlr_foreign_toplevel_manager_v1_add_listener(manager, &manager_listener, NULL);
	} else if (strcmp(interface, wl_seat_interface.name) == 0 && !seat) {
		uint32_t bind_version = version < 5 ? version : 5;
		seat = wl_registry_bind(registry, name, &wl_seat_interface, bind_version);
		if (seat)
			wl_seat_add_listener(seat, &seat_listener, NULL);
	}
}

static void registry_global_remove(void *data, struct wl_registry *registry, uint32_t name)
{
	(void)data;
	(void)registry;
	(void)name;
}

static const struct wl_registry_listener registry_listener = {
	.global = registry_global,
	.global_remove = registry_global_remove,
};

static struct toplevel *find_toplevel(unsigned long id)
{
	struct toplevel *tl;
	wl_list_for_each(tl, &toplevels, link) {
		if (tl->id == (uint32_t)id)
			return tl;
	}
	return NULL;
}

static void emit_snapshot(void)
{
	struct toplevel *tl;

	printf("BEGIN\n");
	wl_list_for_each(tl, &toplevels, link) {
		char flags[3];
		flags[0] = tl->activated ? 'a' : '-';
		flags[1] = tl->minimized ? 'm' : '-';
		flags[2] = '\0';
		printf("W\t%u\t%s\t%s\t%s\n", tl->id, flags, tl->title, tl->app_id);
	}
	printf("END\n");
	fflush(stdout);
	dirty = false;
}

static void handle_command(const char *line)
{
	char command[32];
	unsigned long id = 0;
	struct toplevel *tl;

	if (sscanf(line, "%31s %lu", command, &id) != 2)
		return;
	tl = find_toplevel(id);
	if (!tl)
		return;
	if (strcmp(command, "activate") == 0) {
		if (seat)
			zwlr_foreign_toplevel_handle_v1_activate(tl->handle, seat);
	} else if (strcmp(command, "close") == 0) {
		zwlr_foreign_toplevel_handle_v1_close(tl->handle);
	}
	if (display)
		wl_display_flush(display);
}

static socklen_t fill_socket_address(struct sockaddr_un *addr)
{
	size_t name_len = strlen(SOCKET_NAME);
	memset(addr, 0, sizeof *addr);
	addr->sun_family = AF_UNIX;
	addr->sun_path[0] = '\0';
	memcpy(addr->sun_path + 1, SOCKET_NAME, name_len);
	return (socklen_t)(offsetof(struct sockaddr_un, sun_path) + 1 + name_len);
}

static int send_command(const char *command, const char *id)
{
	int fd;
	struct sockaddr_un addr;
	socklen_t len;
	char buffer[64];
	int n;

	fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
	if (fd < 0) {
		perror("aura-toplevel: socket");
		return 1;
	}
	len = fill_socket_address(&addr);
	if (connect(fd, (struct sockaddr *)&addr, len) < 0) {
		close(fd);
		return 1;
	}
	n = snprintf(buffer, sizeof buffer, "%s %s\n", command, id);
	if (n > 0) {
		ssize_t written = write(fd, buffer, (size_t)n);
		(void)written;
	}
	close(fd);
	return 0;
}

int main(int argc, char **argv)
{
	struct wl_registry *registry;
	int wl_fd;
	int server_fd;
	struct sockaddr_un addr;
	socklen_t addr_len;

	if (argc == 3 && (strcmp(argv[1], "activate") == 0 || strcmp(argv[1], "close") == 0))
		return send_command(argv[1], argv[2]);

	wl_list_init(&toplevels);

	display = wl_display_connect(NULL);
	if (!display) {
		fprintf(stderr, "aura-toplevel: cannot connect to the Wayland display\n");
		return 1;
	}

	registry = wl_display_get_registry(display);
	wl_registry_add_listener(registry, &registry_listener, NULL);
	wl_display_roundtrip(display);
	if (!manager) {
		fprintf(stderr, "aura-toplevel: the compositor does not support wlr-foreign-toplevel-management\n");
		return 1;
	}

	server_fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
	addr_len = fill_socket_address(&addr);
	if (server_fd < 0 || bind(server_fd, (struct sockaddr *)&addr, addr_len) < 0 || listen(server_fd, 8) < 0) {
		perror("aura-toplevel: control socket");
		return 1;
	}

	wl_fd = wl_display_get_fd(display);
	for (;;) {
		struct pollfd fds[2];
		bool prepared = false;
		int ready;

		if (wl_display_dispatch_pending(display) < 0)
			break;
		if (dirty)
			emit_snapshot();

		if (wl_display_prepare_read(display) == 0) {
			prepared = true;
			wl_display_flush(display);
		}

		fds[0].fd = wl_fd;
		fds[0].events = POLLIN;
		fds[0].revents = 0;
		fds[1].fd = server_fd;
		fds[1].events = POLLIN;
		fds[1].revents = 0;

		ready = poll(fds, 2, -1);
		if (ready < 0) {
			if (prepared)
				wl_display_cancel_read(display);
			if (errno == EINTR)
				continue;
			break;
		}

		if (fds[0].revents & (POLLIN | POLLERR | POLLHUP)) {
			if (prepared) {
				if (wl_display_read_events(display) < 0)
					break;
			} else if (wl_display_dispatch(display) < 0) {
				break;
			}
		} else if (prepared) {
			wl_display_cancel_read(display);
		}

		if (fds[1].revents & POLLIN) {
			int client_fd = accept(server_fd, NULL, NULL);
			if (client_fd >= 0) {
				char buffer[64] = {0};
				ssize_t got = read(client_fd, buffer, sizeof buffer - 1);
				close(client_fd);
				if (got > 0)
					handle_command(buffer);
			}
		}
	}

	close(server_fd);
	wl_display_disconnect(display);
	return 0;
}
