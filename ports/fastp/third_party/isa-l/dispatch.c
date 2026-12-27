/* Not part of isa-l: picks the fastest decoder for this processor (instead of the multibinary*.asm files of isa-l)
   and takes the CRC-32 from libdeflate, so that only the inflate part of isa-l has to be built. */
#include <stddef.h>
#include <stdint.h>
#include "igzip_lib.h"
#include "libdeflate.h"

int decode_huffman_code_block_stateless_base(struct inflate_state *, uint8_t *);
#if defined(__x86_64__)
int decode_huffman_code_block_stateless_01(struct inflate_state *, uint8_t *);
int decode_huffman_code_block_stateless_04(struct inflate_state *, uint8_t *);
#elif defined(__aarch64__)
int decode_huffman_code_block_stateless_aarch64(struct inflate_state *, uint8_t *);
#endif

int decode_huffman_code_block_stateless(struct inflate_state *state, uint8_t *start_out)
{
#if defined(__x86_64__)
	__builtin_cpu_init();
	if (__builtin_cpu_supports("avx2") && __builtin_cpu_supports("bmi2")) return decode_huffman_code_block_stateless_04(state, start_out);
	if (__builtin_cpu_supports("sse4.1")) return decode_huffman_code_block_stateless_01(state, start_out);
	return decode_huffman_code_block_stateless_base(state, start_out);
#elif defined(__aarch64__)
	return decode_huffman_code_block_stateless_aarch64(state, start_out);
#else
	return decode_huffman_code_block_stateless_base(state, start_out);
#endif
}

uint32_t crc32_gzip_refl(uint32_t crc, const unsigned char *buf, uint64_t len) { return libdeflate_crc32(crc, buf, len); }

uint32_t isal_adler32(uint32_t init, const unsigned char *buf, uint64_t len) { return libdeflate_adler32(init, buf, len); }

/* as in igzip/adler32_base.c: the lower half is kept minus one */
uint32_t isal_adler32_bam1(uint32_t adler32, const unsigned char *start, uint64_t length)
{
	uint64_t a = adler32 & 0xffff;
	a = a == 65520 ? 0 : a + 1;
	a = libdeflate_adler32((adler32 & 0xffff0000) | a, start, length);
	return (a & 0xffff0000) | ((a & 0xffff) == 0 ? 65520 : (a & 0xffff) - 1);
}
void isal_gzip_header_init(struct isal_gzip_header *gz_hdr)
{
	gz_hdr->text = 0;
	gz_hdr->time = 0;
	gz_hdr->xflags = 0;
	gz_hdr->os = 0xff;
	gz_hdr->extra = NULL;
	gz_hdr->extra_buf_len = 0;
	gz_hdr->extra_len = 0;
	gz_hdr->name = NULL;
	gz_hdr->name_buf_len = 0;
	gz_hdr->comment = NULL;
	gz_hdr->comment_buf_len = 0;
	gz_hdr->hcrc = 0;
	gz_hdr->flags = 0;
}

void isal_zlib_header_init(struct isal_zlib_header *z_hdr)
{
	z_hdr->info = 0;
	z_hdr->level = 0;
	z_hdr->dict_id = 0;
	z_hdr->dict_flag = 0;
}

