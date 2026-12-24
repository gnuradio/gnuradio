/* -*- c++ -*- */
/*
 * Copyright 2026 Free Software Foundation, Inc.
 *
 * This file is part of GNU Radio
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 *
 */

#ifndef INCLUDED_BLOCKS_VECTOR_SLICE_H
#define INCLUDED_BLOCKS_VECTOR_SLICE_H

#include <gnuradio/blocks/api.h>
#include <gnuradio/sync_block.h>

namespace gr {
namespace blocks {

/*!
 * \brief Keep a contiguous part of every input vector.
 * \ingroup stream_operators_blk
 *
 * \details
 * For every input vector of \p in_vlen items, the block outputs a vector of
 * \p out_vlen items, copied from the input vector starting at index \p start.
 *
 * This does the same as a Vector to Stream, Keep M in N and Stream to Vector
 * chain, without splitting the vectors into single items.
 */
class BLOCKS_API vector_slice : virtual public sync_block
{
public:
    // gr::blocks::vector_slice::sptr
    typedef std::shared_ptr<vector_slice> sptr;

    /*!
     * Make a vector slice block
     *
     * \param itemsize the size of one vector element in bytes
     * \param in_vlen number of elements in each input vector
     * \param out_vlen number of elements in each output vector (1 to in_vlen)
     * \param start index of the first element to keep (start + out_vlen <= in_vlen)
     */
    static sptr make(size_t itemsize, size_t in_vlen, size_t out_vlen, size_t start);
};

} /* namespace blocks */
} /* namespace gr */

#endif /* INCLUDED_BLOCKS_VECTOR_SLICE_H */
