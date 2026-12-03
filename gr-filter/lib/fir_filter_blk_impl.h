/* -*- c++ -*- */
/*
 * Copyright 2004,2012,2018 Free Software Foundation, Inc.
 *
 * This file is part of GNU Radio
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 *
 */

#ifndef FIR_FILTER_BLK_IMPL_H
#define FIR_FILTER_BLK_IMPL_H

#include <gnuradio/filter/fir_filter.h>
#include <gnuradio/filter/fir_filter_blk.h>
#include <pmt/pmt.h>

#include <cstdint>
#include <optional>

namespace gr {
namespace filter {

template <class IN_T, class OUT_T, class TAP_T>
class FILTER_API fir_filter_blk_impl : public fir_filter_blk<IN_T, OUT_T, TAP_T>
{
private:
    kernel::fir_filter<IN_T, OUT_T, TAP_T> d_fir;
    bool d_updated;
    const pmt::pmt_t d_taps_tag_key;
    //! Absolute offset of the last "taps" tag that was already handled.
    std::optional<uint64_t> d_applied_taps_tag;

    //! Convert the PMT value of a "taps" tag into a tap vector of TAP_T.
    static std::vector<TAP_T> taps_from_pmt(const pmt::pmt_t& value);

public:
    fir_filter_blk_impl(int decimation, const std::vector<TAP_T>& taps);

    void set_taps(const std::vector<TAP_T>& taps) override;
    std::vector<TAP_T> taps() const override;

    int work(int noutput_items,
             gr_vector_const_void_star& input_items,
             gr_vector_void_star& output_items) override;
};

} /* namespace filter */
} /* namespace gr */

#endif /* FIR_FILTER_BLK_IMPL_H */
