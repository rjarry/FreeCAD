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

// Reports progress on the launcher from another thread while the progress update holds the
// sequencer mutex, as the workers of a parallel OCC algorithm do through Part::ProgressIndicator.
class ReportingSequencer: public Base::SequencerBase
{
public:
    Base::SequencerLauncher* launcher = nullptr;
    std::thread worker;
    bool reportedWhileUpdating = false;
    int updates = 0;

protected:
    void setProgress(size_t /*value*/) override
    {
        if (updates++ > 0) {
            return;
        }
        std::promise<void> done;
        std::future<void> reported = done.get_future();
        worker = std::thread([this, done = std::move(done)]() mutable {
            launcher->setText("worker");
            launcher->setProgress(7);
            launcher->next();
            done.set_value();
        });
        reportedWhileUpdating = reported.wait_for(std::chrono::seconds(5))
            == std::future_status::ready;
    }
};

class CountingSequencer: public Base::SequencerBase
{
public:
    int updates = 0;

protected:
    void setProgress(size_t /*value*/) override
    {
        updates++;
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

TEST(Sequencer, progressFromOtherThreadIsDroppedWhileUpdating)
{
    ReportingSequencer sequencer;
    {
        Base::SequencerLauncher launcher("test", 10);
        sequencer.launcher = &launcher;
        launcher.setProgress(5);
        sequencer.worker.join();
    }
    EXPECT_TRUE(sequencer.reportedWhileUpdating);
    EXPECT_EQ(sequencer.updates, 1);
}

TEST(Sequencer, progressFromOtherThreadIsForwarded)
{
    CountingSequencer sequencer;
    {
        Base::SequencerLauncher launcher("test", 10);
        std::thread([&launcher] { launcher.setProgress(5); }).join();
    }
    EXPECT_EQ(sequencer.updates, 1);
}
// NOLINTEND(cppcoreguidelines-*,readability-*)
