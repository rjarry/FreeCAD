#include <gtest/gtest.h>

#include <Base/Sequencer.h>

#include <chrono>
#include <future>
#include <memory>
#include <thread>

namespace
{

// Polls wasCanceled() from another thread while the progress update holds the sequencer mutex,
// as an OCC worker thread does when the GUI processes events during a progress update.
class PollingSequencer: public Base::SequencerBase
{
public:
    bool polledWhileUpdating = false;

protected:
    void setProgress(size_t /*value*/) override
    {
        auto done = std::make_shared<std::promise<void>>();
        std::future<void> polled = done->get_future();
        // detached: if the poll blocks, it must not hold up the test when this returns
        std::thread([done] {
            (void)Base::SequencerBase::Instance().wasCanceled();
            done->set_value();
        }).detach();
        polledWhileUpdating = polled.wait_for(std::chrono::seconds(5)) == std::future_status::ready;
    }
};

}  // namespace

// NOLINTBEGIN(cppcoreguidelines-*,readability-*)
TEST(Sequencer, wasCanceledDoesNotWaitForProgressUpdate)
{
    PollingSequencer sequencer;
    {
        Base::SequencerLauncher launcher("test", 10);
        launcher.setProgress(5);
    }
    EXPECT_TRUE(sequencer.polledWhileUpdating);
}
// NOLINTEND(cppcoreguidelines-*,readability-*)
