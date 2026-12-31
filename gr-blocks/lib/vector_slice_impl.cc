/* -*- c++ -*- */
/*
 * Copyright 2026 Free Software Foundation, Inc.
 *
 * This file is part of GNU Radio
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 *
 */

#include "vector_slice_impl.h"
#include <gnuradio/io_signature.h>
#include <cstring>
#include <stdexcept>

namespace gr {
namespace blocks {

vector_slice::sptr
vector_slice::make(size_t itemsize, size_t in_vlen, size_t out_vlen, size_t start)
{
    return gnuradio::make_block_sptr<vector_slice_impl>(
        itemsize, in_vlen, out_vlen, start);
}

vector_slice_impl::vector_slice_impl(size_t itemsize,
                                     size_t in_vlen,
                                     size_t out_vlen,
                                     size_t start)
    : sync_block("vector_slice",
                 io_signature::make(1, 1, itemsize * in_vlen),
                 io_signature::make(1, 1, itemsize * out_vlen)),
      d_in_bytes(itemsize * in_vlen),
      d_out_bytes(itemsize * out_vlen),
      d_start_bytes(itemsize * start)
{
    if (itemsize == 0) {
        throw std::invalid_argument("vector_slice: itemsize must be at least 1");
    }
    if (out_vlen == 0) {
        throw std::invalid_argument("vector_slice: out_vlen must be at least 1");
    }
    if (out_vlen > in_vlen || start > in_vlen - out_vlen) {
        throw std::invalid_argument(
            "vector_slice: start + out_vlen must not be larger than in_vlen");
    }
}

int vector_slice_impl::work(int noutput_items,
                            gr_vector_const_void_star& input_items,
                            gr_vector_void_star& output_items)
{
    const char* in = static_cast<const char*>(input_items[0]) + d_start_bytes;
    char* out = static_cast<char*>(output_items[0]);

    for (int i = 0; i < noutput_items; i++) {
        std::memcpy(out, in, d_out_bytes);
        in += d_in_bytes;
        out += d_out_bytes;
    }

    return noutput_items;
}

} /* namespace blocks */
} /* namespace gr */
