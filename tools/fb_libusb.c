#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <sys/stat.h>
#include <libusb-1.0/libusb.h>

static int fb_send(libusb_device_handle *h, uint8_t ep_out, const void *buf, int len, int timeout) {
    int xfer = 0;
    int r = libusb_bulk_transfer(h, ep_out, (unsigned char *)buf, len, &xfer, timeout);
    if (r != 0) {
        fprintf(stderr, "bulk out err %d (%s)\n", r, libusb_error_name(r));
        return -1;
    }
    return xfer;
}

static int fb_read_status(libusb_device_handle *h, uint8_t ep_in, char *out, int out_sz, int timeout) {
    unsigned char buf[256];
    for (;;) {
        int xfer = 0;
        int r = libusb_bulk_transfer(h, ep_in, buf, 64, &xfer, timeout);
        if (r != 0) {
            fprintf(stderr, "bulk in err %d (%s)\n", r, libusb_error_name(r));
            return -1;
        }
        if (xfer < 4) continue;
        buf[xfer] = 0;
        if (memcmp(buf, "INFO", 4) == 0) {
            printf("(bootloader) %s\n", (char *)buf + 4);
            continue;
        }
        if (memcmp(buf, "TEXT", 4) == 0) {
            printf("%s", (char *)buf + 4);
            continue;
        }
        if (out && out_sz > 0) {
            snprintf(out, out_sz, "%s", (char *)buf);
        }
        if (memcmp(buf, "OKAY", 4) == 0) return 0;
        if (memcmp(buf, "DATA", 4) == 0) return 1;
        if (memcmp(buf, "FAIL", 4) == 0) {
            fprintf(stderr, "FAILED (remote: '%s')\n", (char *)buf + 4);
            return -2;
        }
        fprintf(stderr, "UNKNOWN resp: %s\n", (char *)buf);
        return -3;
    }
}

static int fb_cmd(libusb_device_handle *h, uint8_t ep_out, uint8_t ep_in, const char *cmd, char *resp, int resp_sz, int timeout) {
    if (fb_send(h, ep_out, cmd, (int)strlen(cmd), timeout) < 0) return -1;
    return fb_read_status(h, ep_in, resp, resp_sz, timeout);
}

static int fb_download(libusb_device_handle *h, uint8_t ep_out, uint8_t ep_in, const char *path) {
    struct stat st;
    if (stat(path, &st) != 0) { perror("stat"); return -1; }
    uint32_t size = (uint32_t)st.st_size;
    FILE *fp = fopen(path, "rb");
    if (!fp) { perror("fopen"); return -1; }

    char cmd[64], resp[256];
    snprintf(cmd, sizeof(cmd), "download:%08x", size);
    int r = fb_cmd(h, ep_out, ep_in, cmd, resp, sizeof(resp), 10000);
    if (r != 1) {
        fprintf(stderr, "download handshake failed: %s\n", resp);
        fclose(fp);
        return -1;
    }
    printf("Sending '%s' (%u KB)...\n", path, size / 1024);

    const size_t CHUNK = 1024 * 1024;
    unsigned char *buf = malloc(CHUNK);
    uint32_t sent = 0;
    while (sent < size) {
        size_t want = (size - sent > CHUNK) ? CHUNK : (size - sent);
        size_t n = fread(buf, 1, want, fp);
        if (n == 0) break;
        if (fb_send(h, ep_out, buf, (int)n, 30000) != (int)n) {
            free(buf); fclose(fp); return -1;
        }
        sent += (uint32_t)n;
    }
    free(buf);
    fclose(fp);

    r = fb_read_status(h, ep_in, resp, sizeof(resp), 30000);
    if (r != 0) {
        fprintf(stderr, "download final status failed: %s\n", resp);
        return -1;
    }
    printf("OKAY\n");
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s getvar <k> | reboot | boot <img> | flash <part> <img>\n", argv[0]);
        return 1;
    }

    libusb_context *ctx = NULL;
    if (libusb_init(&ctx) != 0) return 1;

    libusb_device **list = NULL;
    ssize_t cnt = libusb_get_device_list(ctx, &list);
    libusb_device_handle *h = NULL;
    int iface_num = -1;
    uint8_t ep_in = 0, ep_out = 0;

    for (ssize_t i = 0; i < cnt && !h; i++) {
        struct libusb_device_descriptor desc;
        if (libusb_get_device_descriptor(list[i], &desc) != 0) continue;
        if (desc.idVendor != 0x18d1 || (desc.idProduct != 0xd00d && desc.idProduct != 0x4ee0)) continue;
        fprintf(stderr, "Found %04x:%04x bNumConfigurations=%d\n", desc.idVendor, desc.idProduct, desc.bNumConfigurations);
        struct libusb_config_descriptor *cfg = NULL;
        int cr = libusb_get_active_config_descriptor(list[i], &cfg);
        if (cr != 0) cr = libusb_get_config_descriptor(list[i], 0, &cfg);
        if (cr != 0) {
            fprintf(stderr, "get_config_descriptor failed: %s\n", libusb_error_name(cr));
            continue;
        }
        for (int j = 0; j < cfg->bNumInterfaces && !h; j++) {
            const struct libusb_interface_descriptor *alt = &cfg->interface[j].altsetting[0];
            fprintf(stderr, "  iface %d: class=0x%02x sub=0x%02x proto=0x%02x eps=%d\n",
                    alt->bInterfaceNumber, alt->bInterfaceClass, alt->bInterfaceSubClass, alt->bInterfaceProtocol, alt->bNumEndpoints);
            if (alt->bInterfaceClass == 0xff && alt->bInterfaceSubClass == 0x42 && alt->bInterfaceProtocol == 0x03) {
                for (int k = 0; k < alt->bNumEndpoints; k++) {
                    uint8_t addr = alt->endpoint[k].bEndpointAddress;
                    if (addr & 0x80) ep_in = addr;
                    else ep_out = addr;
                }
                int or = libusb_open(list[i], &h);
                if (or == 0) {
                    iface_num = alt->bInterfaceNumber;
                } else {
                    fprintf(stderr, "libusb_open failed: %s\n", libusb_error_name(or));
                }
            }
        }
        libusb_free_config_descriptor(cfg);
    }
    libusb_free_device_list(list, 1);

    if (!h) {
        fprintf(stderr, "No fastboot device (18d1:d00d) found.\n");
        libusb_exit(ctx);
        return 2;
    }

    if (libusb_claim_interface(h, iface_num) != 0) {
        fprintf(stderr, "Failed to claim fastboot interface %d\n", iface_num);
        libusb_close(h);
        libusb_exit(ctx);
        return 3;
    }

    char resp[256] = {0};
    int rc = 0;
    if (strcmp(argv[1], "getvar") == 0 && argc >= 3) {
        char cmd[128];
        snprintf(cmd, sizeof(cmd), "getvar:%s", argv[2]);
        rc = fb_cmd(h, ep_out, ep_in, cmd, resp, sizeof(resp), 10000);
        if (rc == 0) printf("%s: %s\n", argv[2], resp + 4);
    } else if (strcmp(argv[1], "reboot") == 0) {
        rc = fb_cmd(h, ep_out, ep_in, "reboot", resp, sizeof(resp), 10000);
        if (rc == 0) printf("Rebooting... OKAY\n");
    } else if (strcmp(argv[1], "boot") == 0 && argc >= 3) {
        if (fb_download(h, ep_out, ep_in, argv[2]) == 0) {
            printf("Booting...\n");
            rc = fb_cmd(h, ep_out, ep_in, "boot", resp, sizeof(resp), 30000);
            if (rc == 0) printf("Boot OKAY\n");
        } else rc = -1;
    } else if (strcmp(argv[1], "set_active") == 0 && argc >= 3) {
        char cmd[64];
        snprintf(cmd, sizeof(cmd), "set_active:%s", argv[2]);
        rc = fb_cmd(h, ep_out, ep_in, cmd, resp, sizeof(resp), 10000);
        if (rc == 0) printf("Set active slot %s... OKAY\n", argv[2]);
    } else if (strcmp(argv[1], "flash") == 0 && argc >= 4) {
        if (fb_download(h, ep_out, ep_in, argv[3]) == 0) {
            char cmd[128];
            snprintf(cmd, sizeof(cmd), "flash:%s", argv[2]);
            printf("Flashing %s...\n", argv[2]);
            rc = fb_cmd(h, ep_out, ep_in, cmd, resp, sizeof(resp), 60000);
            if (rc == 0) printf("Flash OKAY\n");
        } else rc = -1;
    } else {
        fprintf(stderr, "Invalid command.\n");
        rc = 1;
    }

    libusb_release_interface(h, iface_num);
    libusb_close(h);
    libusb_exit(ctx);
    return rc == 0 ? 0 : 4;
}
