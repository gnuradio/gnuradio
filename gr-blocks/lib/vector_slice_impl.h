/* -*- c++ -*- */
/*
 * Copyright 2026 Free Software Foundation, Inc.
 *
 * This file is part of GNU Radio
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 *
 */

#ifndef INCLUDED_VECTOR_SLICE_IMPL_H
#define INCLUDED_VECTOR_SLICE_IMPL_H

#include <gnuradio/blocks/vector_slice.h>

namespace gr {
namespace blocks {

class BLOCKS_API vector_slice_impl : public vector_slice
{
private:
    const size_t d_in_bytes;    // bytes in one input vector
    const size_t d_out_bytes;   // bytes in one output vector
    const size_t d_start_bytes; // byte offset of the slice in the input vector

public:
    vector_slice_impl(size_t itemsize, size_t in_vlen, size_t out_vlen, size_t start);

    int work(int noutput_items,
             gr_vector_const_void_star& input_items,
             gr_vector_void_star& output_items) override;
};

} /* namespace blocks */
} /* namespace gr */

#endif /* INCLUDED_VECTOR_SLICE_IMPL_H */
