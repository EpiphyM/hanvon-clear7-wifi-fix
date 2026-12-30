#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <libmtp.h>

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "Usage: %s <local_file> <remote_filename>\n", argv[0]);
        return 1;
    }
    const char *local_path = argv[1];
    const char *remote_name = argv[2];

    struct stat st;
    if (stat(local_path, &st) != 0) {
        perror("stat");
        return 1;
    }

    LIBMTP_Init();
    LIBMTP_mtpdevice_t *dev = LIBMTP_Get_First_Device();
    if (!dev) {
        fprintf(stderr, "No MTP device found.\n");
        return 2;
    }

    if (LIBMTP_Get_Storage(dev, LIBMTP_STORAGE_SORTBY_NOTSORTED) != 0 || !dev->storage) {
        fprintf(stderr, "Could not get storage.\n");
        LIBMTP_Release_Device(dev);
        return 3;
    }

    printf("Storage: %s (id=0x%08x)\n",
           dev->storage->StorageDescription ? dev->storage->StorageDescription : "(default)",
           dev->storage->id);

    LIBMTP_file_t *f = LIBMTP_new_file_t();
    f->filename = strdup(remote_name);
    f->filesize = (uint64_t)st.st_size;
    f->filetype = LIBMTP_FILETYPE_UNKNOWN;
    f->parent_id = LIBMTP_FILES_AND_FOLDERS_ROOT;
    f->storage_id = dev->storage->id;

    int ret = LIBMTP_Send_File_From_File(dev, local_path, f, NULL, NULL);
    if (ret != 0) {
        fprintf(stderr, "LIBMTP_Send_File_From_File failed (ret=%d)\n", ret);
        LIBMTP_Dump_Errorstack(dev);
        LIBMTP_Clear_Errorstack(dev);
    } else {
        printf("SUCCESS! Sent %s (%llu bytes) to ROOT, new item_id=%u\n",
               remote_name, (unsigned long long)f->filesize, f->item_id);
    }

    LIBMTP_destroy_file_t(f);
    LIBMTP_Release_Device(dev);
    return ret == 0 ? 0 : 4;
}
