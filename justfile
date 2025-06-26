sync:
	# make sure mnt is unmounted.
	fusermount -u mnt || true
	./init.py mnt &
	sleep .5
	cd mnt; netns-exec wg_home2 rsync -r --progress --size-only --delete -f'- *.sdr' Library/ rem:/home/root/books/
	cd mnt/cuora; rmapi mkdir cuora; rmapi mput cuora
	cd mnt/dromaius; rmapi mkdir dromaius; rmapi mput dromaius
	cd mnt/Master; rmapi mkdir Master; rmapi mput Master
